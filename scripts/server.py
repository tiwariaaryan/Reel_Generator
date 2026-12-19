#!/usr/bin/env python3
"""
Claude Influence Studio — web server (zero external dependencies).
Uses Python's built-in http.server so it works on any Python 3.8+.
"""

import json
import mimetypes
import os
import subprocess
import sys
import threading
import uuid
import webbrowser
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

BASE_DIR = Path(__file__).resolve().parent.parent
EXPORT_DIR = BASE_DIR / "export"
PROJECTS_DIR = BASE_DIR / "projects"
WEB_DIR = BASE_DIR / "web"
VENV_PYTHON = str(BASE_DIR / "venv" / "bin" / "python")
SCRIPTS_DIR = BASE_DIR / "scripts"

jobs = {}


def load_env():
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, val = line.split("=", 1)
                os.environ.setdefault(key.strip(), val.strip().strip("\"'"))


load_env()


class StudioHandler(BaseHTTPRequestHandler):

    def log_message(self, format, *args):
        pass

    def _send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filepath):
        path = Path(filepath)
        if not path.exists() or not path.is_file():
            self.send_error(404)
            return
        mime, _ = mimetypes.guess_type(str(path))
        mime = mime or "application/octet-stream"
        size = path.stat().st_size
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(size))
        if mime.startswith("video/"):
            self.send_header("Accept-Ranges", "bytes")
        self.end_headers()
        with open(path, "rb") as f:
            while chunk := f.read(65536):
                self.wfile.write(chunk)

    def _read_body(self):
        length = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(length)) if length else {}

    # ── Routes ──

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "":
            self._send_file(WEB_DIR / "index.html")

        elif path.startswith("/videos/"):
            filename = path[len("/videos/"):]
            self._send_file(EXPORT_DIR / filename)

        elif path == "/api/skill-chain":
            self._send_file(BASE_DIR / "skill-chain.json")

        elif path.startswith("/assets/"):
            filename = path[len("/assets/"):]
            self._send_file(BASE_DIR / "assets" / filename)

        elif path.startswith("/raw/"):
            filename = path[len("/raw/"):]
            self._send_file(BASE_DIR / "Raw" / filename)

        elif path.startswith("/previews/"):
            filename = path[len("/previews/"):]
            self._send_file(BASE_DIR / "previews" / filename)

        elif path == "/api/videos":
            self._handle_list_videos()

        elif path.startswith("/api/jobs/"):
            job_id = path.split("/")[-1]
            self._handle_job_status(job_id)

        else:
            self.send_error(404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/api/generate":
            self._handle_generate()
        elif path == "/api/ai-script":
            self._handle_ai_script()
        elif path == "/api/voice-preview":
            self._handle_voice_preview()
        elif path.startswith("/api/delete/"):
            filename = path[len("/api/delete/"):]
            self._handle_delete(filename)
        else:
            self.send_error(404)

    # ── API Handlers ──

    def _handle_list_videos(self):
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
        videos = []
        for f in sorted(EXPORT_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = f.stat()
            meta = {}
            project_name = f.stem

            # Exact match first, then timestamp-suffixed match
            project_dir = PROJECTS_DIR / project_name
            if project_dir.is_dir():
                meta_file = project_dir / "meta.json"
                if meta_file.exists():
                    try:
                        meta = json.loads(meta_file.read_text())
                    except Exception:
                        pass

            dur = None
            try:
                probe = subprocess.run(
                    ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                     "-of", "default=noprint_wrappers=1:nokey=1", str(f)],
                    capture_output=True, text=True, timeout=5,
                )
                if probe.returncode == 0 and probe.stdout.strip():
                    dur = round(float(probe.stdout.strip()), 1)
            except Exception:
                pass

            # Derive readable topic from filename
            fallback_topic = project_name.rsplit("-", 2)[0].replace("-", " ").title()

            videos.append({
                "filename": f.name,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "created": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M"),
                "topic": meta.get("topic", fallback_topic),
                "duration": dur,
                "url": f"/videos/{f.name}",
                "project": project_name,
            })
        self._send_json(videos)

    def _handle_generate(self):
        data = self._read_body()
        job_id = str(uuid.uuid4())[:8]

        script_text = data.get("script", "").strip()
        topic = data.get("topic", "AI Tools Demo").strip()
        style = data.get("style", "light")
        voice_engine = data.get("voiceEngine", "edge")
        voice_name = data.get("voiceName", "en-US-GuyNeural")
        duration = int(data.get("duration", 30))
        tier = data.get("tier", "standard")
        video_type = data.get("videoType", "none")
        bgm = data.get("bgm", "assets/brand/bgm/tech-beat.wav")

        # Resolve active skills from skill-chain.json
        chain_file = BASE_DIR / "skill-chain.json"
        active_skills = []
        if chain_file.exists():
            try:
                chain = json.loads(chain_file.read_text())
                tiers = chain.get("tiers", {})
                if tier in tiers:
                    active_skills = list(tiers[tier].get("skills", []))
                if tier == "premium" and isinstance(active_skills, str):
                    active_skills = list(tiers.get("standard", {}).get("skills", []))
                if tier == "premium" and video_type != "none":
                    type_skills = chain.get("video_types", {}).get(video_type, {}).get("add_skills", [])
                    active_skills = list(set(active_skills) | set(type_skills))
            except Exception:
                pass

        jobs[job_id] = {
            "id": job_id,
            "status": "running",
            "topic": topic,
            "tier": tier,
            "videoType": video_type,
            "activeSkills": active_skills,
            "logs": [],
            "started": datetime.now().isoformat(),
            "completed": None,
        }

        if active_skills:
            jobs[job_id]["logs"].append(f"  Quality: {tier.upper()} | Skills: {len(active_skills)}")
            jobs[job_id]["logs"].append(f"  Active: {', '.join(active_skills)}")
            jobs[job_id]["logs"].append("")

        def run_pipeline():
            python = VENV_PYTHON if Path(VENV_PYTHON).exists() else sys.executable
            cmd = [
                python, str(SCRIPTS_DIR / "pipeline.py"),
                "--topic", topic,
                "--style", style,
                "--voice-engine", voice_engine,
                "--voice", voice_name if voice_name != "aaryan" else "en-US-GuyNeural",
                "--duration", str(duration),
            ]
            if script_text:
                cmd.extend(["--script", script_text])
            if bgm == "none":
                cmd.append("--no-bgm")  # will need pipeline support

            try:
                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    cwd=str(BASE_DIR),
                )
                for line in process.stdout:
                    jobs[job_id]["logs"].append(line.rstrip())
                process.wait()
                jobs[job_id]["status"] = "completed" if process.returncode == 0 else "failed"
            except Exception as e:
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["logs"].append(f"Error: {e}")

            jobs[job_id]["completed"] = datetime.now().isoformat()

        threading.Thread(target=run_pipeline, daemon=True).start()
        self._send_json({"jobId": job_id})

    def _handle_job_status(self, job_id):
        job = jobs.get(job_id)
        if not job:
            self._send_json({"error": "Job not found"}, 404)
            return
        self._send_json(job)

    def _handle_ai_script(self):
        data = self._read_body()
        topic = data.get("topic", "")
        duration = int(data.get("duration", 30))
        word_count = int(duration * 2.4)

        api_key = os.environ.get("GOOGLE_API_KEY", "")
        if not api_key:
            self._send_json({
                "error": "no_key",
                "script": "",
                "message": "Add GOOGLE_API_KEY to your .env file to enable AI script generation.",
            })
            return

        try:
            import google.generativeai as genai

            genai.configure(api_key=api_key)
            model = genai.GenerativeModel("gemini-2.0-flash")
            prompt = (
                f"Write a voiceover script for a {duration}-second vertical video reel about: {topic}\n\n"
                f"Requirements:\n"
                f"- Approximately {word_count} words\n"
                f"- Hook in the first sentence\n"
                f"- Conversational, energetic tone\n"
                f"- Short punchy sentences\n"
                f"- End with a call to action\n"
                f"- Return ONLY the spoken words, no stage directions or labels"
            )
            response = model.generate_content(prompt)
            self._send_json({"script": response.text.strip()})
        except ImportError:
            self._send_json({
                "error": "missing_package",
                "script": "",
                "message": "Run: pip install google-generativeai",
            })
        except Exception as e:
            self._send_json({"error": "api_error", "script": "", "message": str(e)})

    def _handle_voice_preview(self):
        data = self._read_body()
        voice = data.get("voice", "en-US-GuyNeural")
        engine = data.get("engine", "edge")
        sample_text = "Hey, welcome to Zero Latency. Let's explore AI together."

        previews_dir = BASE_DIR / "previews"
        previews_dir.mkdir(exist_ok=True)
        safe_name = voice.replace("/", "_").replace(" ", "_")
        preview_path = previews_dir / f"{engine}_{safe_name}.mp3"

        if preview_path.exists():
            self._send_json({"url": f"/previews/{preview_path.name}"})
            return

        if engine == "f5":
            # For voice clone, serve the raw reference sample
            ref = BASE_DIR / "assets" / "brand" / "voice-hype.wav"
            if ref.exists():
                mp3 = previews_dir / "f5_aaryan.mp3"
                subprocess.run([
                    "ffmpeg", "-y", "-i", str(ref),
                    "-t", "5", "-c:a", "libmp3lame", "-b:a", "128k", str(mp3)
                ], capture_output=True, timeout=10)
                if mp3.exists():
                    self._send_json({"url": f"/previews/{mp3.name}"})
                    return
            self._send_json({"error": "no_reference_audio"}, 500)
            return

        # Edge TTS — call the library directly, skip post-processing
        python = VENV_PYTHON if Path(VENV_PYTHON).exists() else sys.executable
        wav_path = previews_dir / f"{engine}_{safe_name}.wav"
        try:
            script = (
                f"import asyncio, edge_tts\n"
                f"async def go():\n"
                f"    c = edge_tts.Communicate('{sample_text}', '{voice}', rate='+8%', pitch='+15Hz')\n"
                f"    await c.save('{wav_path}')\n"
                f"asyncio.run(go())\n"
            )
            result = subprocess.run(
                [python, "-c", script],
                capture_output=True, text=True, timeout=15, cwd=str(BASE_DIR)
            )
            if result.returncode != 0 or not wav_path.exists():
                self._send_json({"error": "tts_failed", "message": result.stderr[-200:]}, 500)
                return

            subprocess.run([
                "ffmpeg", "-y", "-i", str(wav_path),
                "-t", "5", "-c:a", "libmp3lame", "-b:a", "128k", str(preview_path)
            ], capture_output=True, timeout=10)
            wav_path.unlink(missing_ok=True)

            if preview_path.exists():
                self._send_json({"url": f"/previews/{preview_path.name}"})
            else:
                self._send_json({"error": "encode_failed"}, 500)
        except Exception as e:
            self._send_json({"error": str(e)}, 500)

    def _handle_delete(self, filename):
        """Delete a video and ALL related project artifacts."""
        import shutil

        video_file = EXPORT_DIR / filename
        if not video_file.exists():
            self._send_json({"error": "Video not found"}, 404)
            return

        deleted = {"video": str(video_file)}
        video_file.unlink()

        # Find and delete the matching project directory
        stem = Path(filename).stem
        for candidate in PROJECTS_DIR.iterdir():
            if not candidate.is_dir():
                continue
            if candidate.name == stem or stem.startswith(candidate.name) or candidate.name.startswith(stem):
                deleted["project"] = str(candidate)
                shutil.rmtree(candidate, ignore_errors=True)
                break

        # Also check for HyperFrames render artifacts
        renders_dir = EXPORT_DIR / f".{stem}"
        if renders_dir.exists():
            shutil.rmtree(renders_dir, ignore_errors=True)
            deleted["renders"] = str(renders_dir)

        for pattern in [f".{stem}*", f"{stem}*"]:
            for artifact in EXPORT_DIR.glob(pattern):
                if artifact.is_dir():
                    shutil.rmtree(artifact, ignore_errors=True)
                    deleted.setdefault("artifacts", []).append(str(artifact))

        self._send_json({"deleted": deleted})


def main():
    PORT = 5555
    server = HTTPServer(("127.0.0.1", PORT), StudioHandler)
    print(f"\n  Claude Influence Studio")
    print(f"  http://localhost:{PORT}")
    print(f"  Press Ctrl+C to stop\n")
    threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{PORT}")).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Server stopped.")
        server.server_close()


if __name__ == "__main__":
    main()
