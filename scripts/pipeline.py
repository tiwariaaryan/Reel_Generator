#!/usr/bin/env python3
"""
Master pipeline: generate a complete reel from a topic/script.
Ties together voice_gen → timestamps → HyperFrames project → render → compose.

Usage:
  python pipeline.py --topic "5 Free AI Tools Nobody Talks About" --duration 30 --style light
  python pipeline.py --script-file myscript.txt --duration 30 --style dark
  python pipeline.py --topic "Claude Code Tips" --voice-engine f5 --duration 30
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = BASE_DIR / "scripts"
TEMPLATES_DIR = BASE_DIR / "templates"
PROJECTS_DIR = BASE_DIR / "projects"
EXPORT_DIR = BASE_DIR / "export"


def run_step(name: str, cmd: list, **kwargs):
    print(f"[STEP] {name}", flush=True)
    result = subprocess.run(cmd, capture_output=True, text=True, **kwargs)
    if result.stdout:
        for line in result.stdout.strip().split('\n'):
            print(f"  {line}", flush=True)
    if result.returncode != 0:
        print(f"[ERROR] {name} failed:\n{result.stderr[-1200:]}", file=sys.stderr, flush=True)
        return False
    print(f"[DONE] {name}", flush=True)
    return True


def slugify(text: str) -> str:
    import re
    words = re.sub(r'[^a-z0-9\s-]', '', text.lower()).split()[:5]
    return "-".join(words) or "reel"


def _get_audio_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        return float(result.stdout.strip())
    return 0.0


def create_project(topic: str) -> Path:
    """Create a HyperFrames-compatible project directory."""
    slug = slugify(topic)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M")
    project_name = f"{slug}-{timestamp}"
    project_dir = PROJECTS_DIR / project_name
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "assets" / "brand").mkdir(parents=True, exist_ok=True)

    hf_config = {
        "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
        "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
        "paths": {
            "blocks": "compositions",
            "components": "compositions/components",
            "assets": "assets"
        },
        "media": {"autoProxy": True}
    }
    (project_dir / "hyperframes.json").write_text(json.dumps(hf_config, indent=2))

    meta = {
        "id": project_name,
        "name": project_name,
        "topic": topic,
        "createdAt": datetime.now().isoformat(),
        "status": "in_progress"
    }
    (project_dir / "meta.json").write_text(json.dumps(meta, indent=2))

    pkg = {
        "name": project_name,
        "private": True,
        "type": "module",
        "scripts": {
            "dev": "npx --yes hyperframes@0.10.49 preview",
            "check": "npx --yes hyperframes@0.10.49 check",
            "render": "npx --yes hyperframes@0.10.49 render",
            "share": "npx --yes hyperframes@0.10.49 share"
        }
    }
    (project_dir / "package.json").write_text(json.dumps(pkg, indent=2))

    brand_src = BASE_DIR / "assets" / "brand"
    brand_dest = project_dir / "assets" / "brand"
    if brand_src.exists():
        for item in brand_src.iterdir():
            dest = brand_dest / item.name
            if item.is_file():
                shutil.copy2(str(item), str(dest))
            elif item.is_dir():
                shutil.copytree(str(item), str(dest), dirs_exist_ok=True)

    return project_dir


def _split_phrases(text: str) -> list:
    """Split script into 15-20 punchy visual phrases (3-7 words each)."""
    import re
    # Normalize em-dashes and split sentences first
    cleaned = re.sub(r'\s*[—–]\s*', ' — ', text.strip())
    sentences = re.split(r'(?<=[.!?])\s+', cleaned)
    phrases = []
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        # Split on em-dashes, semicolons, colons, or commas followed by space
        parts = re.split(r'\s+—\s+|;\s+|:\s+|,\s+(?=\S)', sent)
        for part in parts:
            part = part.strip().strip('—').strip()
            if not part:
                continue
            words = part.split()
            if len(words) <= 7:
                phrases.append(part)
            else:
                # Chunk long clauses into ~5-word beats
                mid = (len(words) + 1) // 2
                if len(words) > 12:
                    step = 5
                    for idx in range(0, len(words), step):
                        phrases.append(" ".join(words[idx:idx + step]))
                else:
                    phrases.append(" ".join(words[:mid]))
                    phrases.append(" ".join(words[mid:]))
    return [p for p in phrases if len(p.strip()) > 1]


def _align_phrases_to_timestamps(phrases: list, ts_words: list, total_dur: float) -> list:
    """Align each phrase to exact Whisper word timestamps so audio & video never drift."""
    if not phrases:
        return []

    if ts_words and len(ts_words) >= len(phrases):
        total_phrase_words = sum(max(1, len(p.split())) for p in phrases)
        aligned = []
        w_idx = 0
        n_ts = len(ts_words)

        for i, phrase in enumerate(phrases):
            p_word_count = max(1, len(phrase.split()))
            if i == len(phrases) - 1:
                end_idx = n_ts - 1
            else:
                # Proportional consume clamped to leave at least 1 word per remaining phrase
                remaining_phrases = len(phrases) - i - 1
                est_take = max(1, round((p_word_count / max(1, total_phrase_words)) * n_ts))
                end_idx = min(n_ts - 1 - remaining_phrases, w_idx + est_take - 1)
                end_idx = max(w_idx, end_idx)

            start_t = 0.0 if i == 0 else round(aligned[-1]["end"], 3)
            raw_end = float(ts_words[end_idx]["end"])
            # Ensure minimum readable beat duration (1.1s) without exceeding total_dur
            end_t = round(max(start_t + 1.0, min(total_dur, raw_end)), 3)
            if i == len(phrases) - 1:
                end_t = round(max(start_t + 1.0, total_dur), 3)

            aligned.append({"text": phrase, "start": start_t, "end": end_t})
            w_idx = min(n_ts - 1, end_idx + 1)
        return aligned

    # Fallback: proportional to word count across total_dur
    counts = [max(1, len(p.split())) for p in phrases]
    total_w = sum(counts)
    aligned = []
    cursor = 0.0
    for i, (phrase, cnt) in enumerate(zip(phrases, counts)):
        dur = total_dur * (cnt / total_w)
        end_t = round(total_dur if i == len(phrases) - 1 else cursor + dur, 3)
        aligned.append({"text": phrase, "start": round(cursor, 3), "end": end_t})
        cursor = end_t
    return aligned


def _pick_accent(sentence: str) -> str:
    """Pick the most important word to highlight."""
    import re
    words = re.findall(r'\b[A-Za-z]+\b', sentence)
    skip = {'the','a','an','is','are','was','were','and','or','but','to','of','in','on','for',
            'it','its','this','that','with','from','by','at','as','not','no','so','if','do',
            'has','had','have','be','been','will','can','may','just','also','your','you',
            'we','our','i','my','me','he','she','they','them','all','very','more','most'}
    for w in words:
        if w.lower() not in skip and len(w) > 2:
            return w
    return words[0] if words else ""


def generate_reel_data(topic: str, duration: float, style: str, script: str = None, ts_data: dict = None) -> dict:
    """Build dense (15-20 beat) REEL_DATA scenes synced to Whisper word timestamps."""
    import re
    endcard_start = round(duration - 3.5, 1)
    t = topic.split("—")[0].strip() if "—" in topic else topic[:30]
    tshort = topic[:22].upper()

    if not script or script.startswith("This is a placeholder"):
        return _generate_fallback_reel_data(t, tshort, duration, endcard_start, style)

    phrases = _split_phrases(script)
    if len(phrases) < 3:
        return _generate_fallback_reel_data(t, tshort, duration, endcard_start, style)

    ts_words = (ts_data or {}).get("words", [])
    beats = _align_phrases_to_timestamps(phrases, ts_words, endcard_start)

    scenes = []
    icons = ["⚡", "🧠", "🚀", "🎯", "🛠️", "📈", "✨", "💡"]
    accent_colors = ["#E84C42", "#2563EB", "#2EA067", "#E66A2C"] if style == "light" else ["#FACC15", "#60A5FA", "#34D399", "#F87171"]

    for bi, beat in enumerate(beats):
        text = beat["text"]
        s_start = beat["start"]
        s_end = beat["end"]
        low = text.lower()
        accent = _pick_accent(text)

        # Beat 0: Branded Intro + Hook
        if bi == 0:
            words = text.split()
            if len(words) > 4:
                split_idx = max(1, len(words) // 2)
                lead = " ".join(words[:split_idx])
                rest = " ".join(words[split_idx:])
            else:
                lead = tshort
                rest = text
            scenes.append({
                "type": "hook",
                "start": s_start, "end": s_end,
                "badge": "@zerolatency.ai",
                "text": rest if style == "light" else lead,
                "emphasis": lead if style == "light" else "",
                "emphasisAfter": "",
                "highlight": rest if style == "dark" else None,
            })
            continue

        # Final spoken beat: Kinetic closing pop
        if bi == len(beats) - 1:
            words = text.split()
            if len(words) <= 3:
                kw = [{"text": text, "accent": True}]
            else:
                mid = len(words) // 2
                kw = [
                    {"text": " ".join(words[:mid]), "accent": False},
                    {"text": " ".join(words[mid:]), "accent": True},
                ]
            scenes.append({
                "type": "kinetic",
                "start": s_start, "end": s_end,
                "words": kw,
            })
            continue

        # Choose rich visual type based on content + rotation
        nums = re.findall(r'[\d]+[%+xX]?|[$€£][\d,.]+', text)
        if any(k in low for k in ["not just", "instead", "vs", "behind", "ahead", "jargon", "real world"]):
            scenes.append({
                "type": "comparison",
                "start": s_start, "end": s_end,
                "title": accent.title() if accent else "The Shift",
                "leftLabel": "Old Way",
                "leftText": "Passive noise & hype",
                "rightLabel": "Smart Way",
                "rightText": text,
            })
        elif any(k in low for k in ["ai", "model", "tool", "tech", "code", "prompt", "build", "workflow"]):
            scenes.append({
                "type": "terminal",
                "start": s_start, "end": s_end,
                "title": f"{tshort.lower()}.sh",
                "command": f"run --focus {accent.lower() or 'ai'}",
                "output": text,
                "status": "READY",
            })
        elif nums or any(k in low for k in ["save time", "smarter", "faster", "more", "week", "everyday", "ahead"]):
            stat_val = nums[0] if nums else ("10x" if "smarter" in low or "faster" in low else ("100%" if "real" in low else "24/7"))
            scenes.append({
                "type": "stat_pop",
                "start": s_start, "end": s_end,
                "icon": icons[bi % len(icons)],
                "number": stat_val,
                "label": text,
                "color": accent_colors[bi % len(accent_colors)],
            })
        elif any(k in low for k in ["motto", "simple", "curiosity", "replace", "upgrade", "welcome", "dedicated"]):
            scenes.append({
                "type": "quote",
                "start": s_start, "end": s_end,
                "tag": "CORE PRINCIPLE" if "motto" in low or "curiosity" in low else "KEY INSIGHT",
                "text": text,
                "accent": accent,
            })
        else:
            # Rotate between card, checklist, pillars, and workflow
            rot = bi % 4
            if rot == 0:
                scenes.append({
                    "type": "card",
                    "start": s_start, "end": s_end,
                    "title": accent.title() if accent else "Key Point",
                    "items": [{"num": f"{bi:02d}", "text": text, "accent": accent}],
                })
            elif rot == 1:
                scenes.append({
                    "type": "checklist",
                    "start": s_start, "end": s_end,
                    "title": "Action Step",
                    "items": [{"text": text}],
                })
            elif rot == 2:
                words = [w.strip(".,!?") for w in text.split() if len(w.strip(".,!?")) > 2][:3]
                if len(words) >= 2:
                    scenes.append({
                        "type": "pillars",
                        "start": s_start, "end": s_end,
                        "items": [
                            {"icon": icons[(bi + j) % len(icons)], "title": w.title(), "subtitle": "Core"}
                            for j, w in enumerate(words[:3])
                        ],
                    })
                else:
                    scenes.append({
                        "type": "quote",
                        "start": s_start, "end": s_end,
                        "tag": "HIGHLIGHT",
                        "text": text,
                        "accent": accent,
                    })
            else:
                scenes.append({
                    "type": "workflow",
                    "start": s_start, "end": s_end,
                    "title": "Execution",
                    "steps": [{"text": text}],
                })

    return {
        "fps": 30,
        "duration": duration,
        "topicLabel": tshort,
        "endcardStart": endcard_start,
        "scenes": scenes,
        "captions": [],
    }


def _generate_fallback_reel_data(t, tshort, duration, endcard_start, style):
    """Fallback when no script is provided."""
    body_dur = endcard_start - 2.0
    beat = body_dur / 9

    def ts(n):
        return round(2.0 + beat * n, 1)

    return {
        "fps": 30,
        "duration": duration,
        "topicLabel": tshort,
        "endcardStart": endcard_start,
        "scenes": [
            {"type": "hook", "start": 0, "end": 2.0, "text": t,
             "emphasis": "Did you know?" if style == "light" else "",
             "emphasisAfter": "", "highlight": t if style == "dark" else None},
            {"type": "stats", "start": ts(0), "end": ts(1),
             "items": [{"number": "500M+", "label": "AI Users"}, {"number": "10x", "label": "Faster"}, {"number": "24/7", "label": "Available"}]},
            {"type": "card", "start": ts(1), "end": ts(2), "title": "Why It Matters",
             "items": [{"num": "01", "text": "AI is transforming every industry", "accent": "transforming"},
                       {"num": "02", "text": "Tools are free and open-source", "accent": "free"},
                       {"num": "03", "text": "The barrier to entry is gone", "accent": "barrier"}]},
            {"type": "meter", "start": ts(2), "end": ts(3), "title": "Adoption Rate",
             "items": [{"label": "Enterprise", "value": 92, "color": "#2563EB"},
                       {"label": "Startups", "value": 84, "color": "#2EA067"},
                       {"label": "Freelancers", "value": 67, "color": "#E84C42"}]},
            {"type": "workflow", "start": ts(3), "end": ts(4), "title": "How It Works",
             "steps": [{"text": "Pick a topic"}, {"text": "AI writes the script"}, {"text": "Render visual scenes"}, {"text": "Export final MP4"}]},
            {"type": "checklist", "start": ts(4), "end": ts(5), "title": "Topics We Cover",
             "items": [{"text": "Generative AI & LLMs"}, {"text": "Agentic AI Patterns"},
                       {"text": "Free Tools & Frameworks"}, {"text": "Real-World Use Cases"}]},
            {"type": "card", "start": ts(5), "end": ts(6), "title": "What You'll Build",
             "items": [{"num": "01", "text": "Automate repetitive workflows", "accent": "Automate"},
                       {"num": "02", "text": "Build AI-powered applications", "accent": "AI-powered"},
                       {"num": "03", "text": "Create content at scale", "accent": "scale"}]},
            {"type": "pillars", "start": ts(6), "end": ts(7),
             "items": [{"icon": "🔍", "title": "Explore", "subtitle": "Stay Curious"},
                       {"icon": "📚", "title": "Learn", "subtitle": "Build Knowledge"},
                       {"icon": "🚀", "title": "Create", "subtitle": "Ship Projects"}]},
            {"type": "stats", "start": ts(7), "end": ts(8),
             "items": [{"number": "$0", "label": "Cost"}, {"number": "30s", "label": "To Start"}, {"number": "∞", "label": "Potential"}]},
            {"type": "kinetic", "start": ts(8), "end": endcard_start,
             "words": [{"text": "The future", "accent": False}, {"text": "is yours", "accent": False}, {"text": "to build.", "accent": True}]},
        ],
        "captions": [],
    }


def inject_reel_data(template_path: str, reel_data: dict, output_html: str):
    """Inject REEL_DATA into an HTML template and sync data-duration to match."""
    template = Path(template_path).read_text()
    duration = reel_data.get("duration", 30)

    data_injection = f"window.REEL_DATA = {json.dumps(reel_data, indent=2)};"
    inject_script = f"<script>\n{data_injection}\n</script>\n"

    if '<script src="https://cdn.jsdelivr.net/npm/gsap' in template:
        template = template.replace(
            '<script src="https://cdn.jsdelivr.net/npm/gsap',
            inject_script + '<script src="https://cdn.jsdelivr.net/npm/gsap'
        )
    else:
        template = template.replace('</head>', inject_script + '</head>')

    # Sync the HTML data-duration attribute to match the actual reel duration
    import re
    template = re.sub(
        r'data-duration="[^"]*"',
        f'data-duration="{duration}"',
        template,
        count=1,
    )

    Path(output_html).write_text(template)
    print(f"  [inject] Wrote {output_html} (duration={duration}s)")


def main():
    parser = argparse.ArgumentParser(description="Generate a complete reel")
    parser.add_argument("--topic", help="Reel topic (auto-generates script)")
    parser.add_argument("--script", help="Voiceover script text")
    parser.add_argument("--script-file", help="File containing voiceover script")
    parser.add_argument("--duration", type=int, default=30, help="Duration in seconds")
    parser.add_argument("--style", choices=["light", "dark"], default="light")
    parser.add_argument("--voice-engine", choices=["edge", "f5"], default="edge")
    parser.add_argument("--voice", default="en-US-GuyNeural", help="edge-tts voice name")
    parser.add_argument("--prosody", default="energetic", help="Voice prosody preset")
    parser.add_argument("--reel-data", help="Custom REEL_DATA JSON file for visuals")
    parser.add_argument("--bgm", help="Background music file path")
    parser.add_argument("--no-bgm", action="store_true", help="Disable background music")
    parser.add_argument("--strict-voice", action="store_true", help="Fail instead of falling back to Edge TTS if f5 fails")
    parser.add_argument("--skip-voice", action="store_true", help="Skip voice generation")
    parser.add_argument("--skip-render", action="store_true", help="Skip video render")
    args = parser.parse_args()

    topic = args.topic or "AI Tools Demo"
    script_text = args.script
    if args.script_file:
        script_text = Path(args.script_file).read_text().strip()
    if not script_text:
        word_count = int(args.duration * 2.4)
        script_text = (
            f"This is a placeholder script about {topic}. "
            f"Replace this with your actual script of about {word_count} words "
            f"for a {args.duration} second reel."
        )
        print(f"  [warn] No script provided. Using placeholder. Provide --script or --script-file.")

    # Create HyperFrames project
    print(f"[STEP] Setting up project", flush=True)
    project_dir = create_project(topic)
    print(f"[INFO] Project: {project_dir.name}", flush=True)
    print(f"[INFO] Topic: {topic} | {args.duration}s | {args.style} | {args.voice_engine}", flush=True)
    print(f"[DONE] Setting up project", flush=True)

    venv_python = str(BASE_DIR / "venv" / "bin" / "python")
    if not Path(venv_python).exists():
        venv_python = sys.executable

    voice_path = str(project_dir / "assets" / "voiceover.wav")
    timestamps_path = str(project_dir / "timestamps.json")
    render_path = str(project_dir / "render.mp4")
    final_path = str(project_dir / "final.mp4")

    # Step 1: Voice generation
    if not args.skip_voice:
        print(f"[STEP] Generating voiceover ({args.voice_engine})", flush=True)
        voice_cmd = [
            venv_python, str(SCRIPTS_DIR / "voice_gen.py"),
            "--engine", args.voice_engine,
            "--voice", args.voice,
            "--script", script_text,
            "--prosody", args.prosody,
            "--output", voice_path,
        ]
        if args.strict_voice:
            voice_cmd.append("--strict-voice")
        if not run_step("Voice Generation", voice_cmd):
            if args.voice_engine == "f5" and not args.strict_voice:
                print(f"[INFO] f5-tts failed, falling back to Edge TTS", flush=True)
                voice_cmd = [
                    venv_python, str(SCRIPTS_DIR / "voice_gen.py"),
                    "--engine", "edge",
                    "--voice", "en-US-GuyNeural",
                    "--script", script_text,
                    "--prosody", args.prosody,
                    "--output", voice_path,
                ]
                if not run_step("Voice Generation (Edge fallback)", voice_cmd):
                    print("Voice generation failed!", file=sys.stderr)
                    sys.exit(1)
            else:
                print("Voice generation failed!", file=sys.stderr)
                sys.exit(1)

        # Step 2: Timestamps
        print(f"[STEP] Extracting word timestamps (Whisper)", flush=True)
        ts_cmd = [
            venv_python, str(SCRIPTS_DIR / "timestamps.py"),
            voice_path,
            "--output", timestamps_path,
            "--model", "base",
        ]
        if not run_step("Word Timestamps", ts_cmd):
            print(f"[WARN] Whisper timestamps failed — captions will be missing", flush=True)

    # Sync composition duration to actual voiceover + end-card
    effective_duration = float(args.duration)
    if Path(voice_path).exists():
        voice_dur = _get_audio_duration(voice_path)
        if voice_dur > 0:
            effective_duration = max(effective_duration, round(voice_dur + 3.5, 1))
            if effective_duration != float(args.duration):
                print(f"[INFO] Adjusted duration to {effective_duration}s to fit {voice_dur:.1f}s voiceover + end-card", flush=True)

    # Load Whisper timestamps early so visuals & captions align to exact spoken words
    ts_data = None
    if Path(timestamps_path).exists():
        ts_data = json.loads(Path(timestamps_path).read_text())

    # Step 3: Build visuals
    if args.reel_data:
        reel_data = json.loads(Path(args.reel_data).read_text())
    else:
        reel_data = generate_reel_data(topic, effective_duration, args.style, script_text, ts_data=ts_data)

    print(f"[STEP] Building visual composition ({len(reel_data.get('scenes', []))} scenes)", flush=True)

    if ts_data:
        reel_data["captions"] = ts_data.get("caption_chunks", [])

    reel_data_path = str(project_dir / "reel_data.json")
    Path(reel_data_path).write_text(json.dumps(reel_data, indent=2))

    template_name = f"kinetic-{args.style}.html"
    template_path = str(TEMPLATES_DIR / template_name)
    project_html = str(project_dir / "index.html")
    inject_reel_data(template_path, reel_data, project_html)
    print(f"[DONE] Building visual composition", flush=True)

    # Step 4: Render via HyperFrames (or Puppeteer fallback)
    if not args.skip_render:
        print(f"[STEP] Rendering video (this may take a minute)", flush=True)
        render_cmd = [
            venv_python, str(SCRIPTS_DIR / "render.py"),
            "--project", str(project_dir),
            "--output", render_path,
            "--duration", str(effective_duration),
        ]
        if not run_step("HyperFrames Render", render_cmd):
            print("Render failed!", file=sys.stderr)
            sys.exit(1)

    # Step 5: Compose final
    if Path(voice_path).exists() and Path(render_path).exists():
        print(f"[STEP] Composing final audio mix (voice + BGM + SFX)", flush=True)
        compose_cmd = [
            venv_python, str(SCRIPTS_DIR / "compose.py"),
            "--video", render_path,
            "--voice", voice_path,
            "--output", final_path,
            "--bgm-volume", "0.08",
        ]
        if args.no_bgm:
            compose_cmd.append("--no-bgm")
        elif args.bgm:
            compose_cmd.extend(["--bgm", args.bgm])
        if run_step("Final Composition", compose_cmd):
            EXPORT_DIR.mkdir(parents=True, exist_ok=True)
            export_path = EXPORT_DIR / f"{project_dir.name}.mp4"
            print(f"[STEP] Exporting final video", flush=True)
            shutil.copy2(final_path, str(export_path))
            print(f"[DONE] Exporting final video", flush=True)
            print(f"[COMPLETE] {export_path}", flush=True)
            print(f"\n{'='*60}")
            print(f"  DONE!")
            print(f"  Final: {export_path}")
            print(f"  Project: {project_dir}")
            print(f"  Preview: cd {project_dir} && npm run dev")
            print(f"  Check:   cd {project_dir} && npm run check")
            print(f"  Share:   cd {project_dir} && npm run share")
            print(f"{'='*60}")

            meta = json.loads((project_dir / "meta.json").read_text())
            meta["status"] = "completed"
            meta["export"] = str(export_path)
            meta["completed"] = datetime.now().isoformat()
            (project_dir / "meta.json").write_text(json.dumps(meta, indent=2))
    else:
        print(f"\n  [info] Partial pipeline completed.")
        print(f"  Voice: {voice_path} ({'exists' if Path(voice_path).exists() else 'missing'})")
        print(f"  Render: {render_path} ({'exists' if Path(render_path).exists() else 'missing'})")
        print(f"  You can preview the composition: cd {project_dir} && npm run dev")
        print(f"  Run again with --skip-voice or --skip-render to complete remaining steps.")


if __name__ == "__main__":
    main()
