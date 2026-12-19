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

        elif path == "/api/bgm":
            self._handle_list_bgm()

        elif path == "/api/key-status":
            has_key = bool(self._get_google_api_keys())
            self._send_json({"hasKey": has_key})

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
        elif path == "/api/save-key":
            self._handle_save_key()
        elif path == "/api/voice-preview":
            self._handle_voice_preview()
        elif path.startswith("/api/delete/"):
            filename = path[len("/api/delete/"):]
            self._handle_delete(filename)
        else:
            self.send_error(404)

    # ── API Handlers ──

    def _handle_list_bgm(self):
        bgm_dir = BASE_DIR / "assets" / "brand" / "bgm"
        tracks = []
        if bgm_dir.exists():
            for f in sorted(bgm_dir.iterdir()):
                if f.is_file() and f.suffix.lower() in {".wav", ".mp3", ".m4a"}:
                    label = f.stem.replace("-", " ").replace("_", " ").title()
                    tracks.append({
                        "name": label,
                        "path": f"assets/brand/bgm/{f.name}",
                        "url": f"/assets/brand/bgm/{f.name}",
                    })
        self._send_json(tracks)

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
                cmd.append("--no-bgm")
            elif bgm:
                cmd.extend(["--bgm", bgm])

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

    def _handle_save_key(self):
        data = self._read_body()
        api_key = data.get("apiKey", "").strip()
        if not api_key:
            self._send_json({"error": "API key cannot be empty"}, 400)
            return

        env_file = BASE_DIR / ".env"
        lines = env_file.read_text().splitlines() if env_file.exists() else []
        updated = False
        new_lines = []
        for line in lines:
            if line.strip().startswith("GOOGLE_API_KEY="):
                new_lines.append(f"GOOGLE_API_KEY={api_key}")
                updated = True
            else:
                new_lines.append(line)
        if not updated:
            new_lines.append(f"GOOGLE_API_KEY={api_key}")
        env_file.write_text("\n".join(new_lines) + "\n")
        os.environ["GOOGLE_API_KEY"] = api_key
        self._send_json({"saved": True})

    def _build_local_script(self, topic: str, reference: str, duration: int) -> str:
        """Fallback script builder when no GOOGLE_API_KEY is configured."""
        import re
        word_budget = max(30, int(duration * 2.4))
        t = topic or "AI Tools That Actually Matter"

        if reference:
            # Adapt user's reference content into a punchy reel script
            raw_sents = [s.strip() for s in re.split(r'(?<=[.!?])\s+', reference.strip()) if s.strip()]
            hook = f"{t}." if t.lower() not in reference.lower() else raw_sents[0]
            body = raw_sents if hook != raw_sents[0] else raw_sents[1:]
            selected = [hook]
            words_used = len(hook.split())
            for s in body:
                if words_used + len(s.split()) > word_budget - 10:
                    break
                selected.append(s)
                words_used += len(s.split())
            if len(selected) == 1 and body:
                selected.append(body[0])
            if not any(k in selected[-1].lower() for k in ["follow", "subscribe", "build", "try"]):
                selected.append("Follow @zerolatency.ai and let's build smarter together.")
            return " ".join(selected)

        return (
            f"Most people overlook {t}—here is why it matters right now. "
            f"Instead of just hype or jargon, {t} helps you save time, work smarter, and build faster in the real world. "
            f"Start small, test one workflow today, and see the difference immediately. "
            f"Follow @zerolatency.ai for weekly breakdowns."
        )

    def _get_google_api_keys(self) -> list:
        """Collect all configured GOOGLE_API_KEY / GEMINI_API_KEY values (including _1, _2, ...)."""
        keys = []
        seen = set()
        for name in ["GOOGLE_API_KEY", "GEMINI_API_KEY"]:
            val = os.environ.get(name, "").strip()
            if val and val not in seen:
                keys.append((name, val))
                seen.add(val)
        for k in sorted(os.environ.keys()):
            if k.startswith("GOOGLE_API_KEY_") or k.startswith("GEMINI_API_KEY_"):
                val = os.environ.get(k, "").strip()
                if val and val not in seen:
                    keys.append((k, val))
                    seen.add(val)
        return keys

    def _handle_ai_script(self):
        data = self._read_body()
        topic = data.get("topic", "").strip()
        reference = data.get("reference", "").strip()
        duration = int(data.get("duration", 30))
        word_count = int(duration * 2.4)

        api_keys = self._get_google_api_keys()
        if not api_keys:
            fallback_script = self._build_local_script(topic, reference, duration)
            self._send_json({
                "script": fallback_script,
                "mode": "local",
                "message": "Generated using built-in local builder (no GOOGLE_API_KEY set). Add your Gemini API key below for full AI rewriting.",
            })
            return

        import urllib.request
        import urllib.error

        ref_block = (
            f"\nReference content & desired style (use this as inspiration for tone, structure, and key points):\n\"\"\"\n{reference}\n\"\"\"\n"
            if reference else ""
        )
        prompt = (
            f"Write a voiceover script for a {duration}-second vertical video reel.\n"
            f"Title / Topic: {topic or 'AI & Tech Breakdown'}\n"
            f"{ref_block}\n"
            f"Requirements:\n"
            f"- Approximately {word_count} words\n"
            f"- Hook in the very first sentence\n"
            f"- Conversational, energetic, zero-fluff tone\n"
            f"- Short punchy sentences (3-7 words per clause where natural) for dynamic visual beats\n"
            f"- End with a clear call to action\n"
            f"- Return ONLY the spoken words, no stage directions, hashtags, or labels"
        )

        payload = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.8, "maxOutputTokens": 600},
        }).encode("utf-8")

        last_err = None
        for key_name, api_key in api_keys:
            for model_name in ["gemini-2.0-flash", "gemini-2.5-flash"]:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
                req = urllib.request.Request(
                    url,
                    data=payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=30) as resp:
                        body = json.loads(resp.read().decode("utf-8"))
                    text = (
                        body.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text", "")
                        .strip()
                    )
                    if text:
                        self._send_json({"script": text, "mode": "gemini", "keyUsed": key_name, "model": model_name})
                        return
                except urllib.error.HTTPError as e:
                    err_body = e.read().decode("utf-8", errors="ignore")[:200]
                    last_err = f"HTTP {e.code}: {err_body}"
                    if e.code in (400, 403, 429):
                        break  # Try next API key on auth/quota errors
                except Exception as e:
                    last_err = str(e)
                    break

        fallback_script = self._build_local_script(topic, reference, duration)
        self._send_json({
            "script": fallback_script,
            "mode": "local",
            "message": f"All {len(api_keys)} Gemini API key(s) failed ({last_err}) — used built-in local builder instead.",
        })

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
                "import asyncio, sys, edge_tts\n"
                "async def go():\n"
                "    c = edge_tts.Communicate(sys.argv[1], sys.argv[2], rate='+8%', pitch='+15Hz')\n"
                "    await c.save(sys.argv[3])\n"
                "asyncio.run(go())\n"
            )
            result = subprocess.run(
                [python, "-c", script, sample_text, voice, str(wav_path)],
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
