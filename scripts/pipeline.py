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
    if result.returncode != 0:
        print(f"[ERROR] {name} failed: {result.stderr[-300:]}", file=sys.stderr, flush=True)
        return False
    if result.stdout:
        for line in result.stdout.strip().split('\n'):
            print(f"  {line}", flush=True)
    print(f"[DONE] {name}", flush=True)
    return True


def slugify(text: str) -> str:
    return "-".join(text.lower().split()[:5]).replace("'", "").replace('"', '')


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


def _split_sentences(text: str) -> list:
    """Split text into clean sentences."""
    import re
    raw = re.split(r'(?<=[.!?])\s+', text.strip())
    return [s.strip() for s in raw if s.strip() and len(s.strip()) > 3]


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


def generate_reel_data(topic: str, duration: int, style: str, script: str = None) -> dict:
    """Build REEL_DATA scenes directly from the user's script text."""
    endcard_start = round(duration - 3.5, 1)
    t = topic.split("—")[0].strip() if "—" in topic else topic[:30]
    tshort = topic[:20].upper()

    if not script or script.startswith("This is a placeholder"):
        return _generate_fallback_reel_data(t, tshort, duration, endcard_start, style)

    sentences = _split_sentences(script)
    if len(sentences) < 3:
        return _generate_fallback_reel_data(t, tshort, duration, endcard_start, style)

    # Reserve first sentence for hook, last for kinetic closing
    hook_text = sentences[0]
    closing_words = sentences[-1].split()
    body_sentences = sentences[1:-1] if len(sentences) > 2 else sentences[1:]

    # Distribute body sentences across scene slots
    body_dur = endcard_start - 2.0
    scene_types = []

    # Decide how many scenes based on sentence count — aim for ~2.5s per scene
    if len(body_sentences) <= 3:
        scene_types = ["card"]
    elif len(body_sentences) <= 5:
        scene_types = ["card", "workflow"]
    elif len(body_sentences) <= 7:
        scene_types = ["card", "workflow", "checklist"]
    elif len(body_sentences) <= 9:
        scene_types = ["card", "workflow", "checklist", "stats"]
    elif len(body_sentences) <= 12:
        scene_types = ["card", "workflow", "checklist", "pillars", "stats"]
    else:
        scene_types = ["card", "workflow", "checklist", "card", "pillars", "stats"]

    # Build scenes from body sentences — distribute evenly, max 3-4 items per scene
    chunk_size = max(2, min(4, len(body_sentences) // len(scene_types)))
    chunks = []
    idx = 0
    for ci in range(len(scene_types)):
        end_idx = idx + chunk_size if ci < len(scene_types) - 1 else len(body_sentences)
        end_idx = min(end_idx, idx + 4)
        chunks.append(body_sentences[idx:end_idx])
        idx = end_idx
        if idx >= len(body_sentences):
            break
    scene_types = scene_types[:len(chunks)]

    beat = body_dur / (len(scene_types) + 1)  # +1 for kinetic at end
    scenes = [
        {
            "type": "hook",
            "start": 0, "end": 2.0,
            "text": hook_text[:40] if len(hook_text) > 40 else hook_text,
            "emphasis": hook_text[:20] if style == "light" and len(hook_text) > 40 else ("" if style == "dark" else ""),
            "emphasisAfter": "",
            "highlight": hook_text[:25] if style == "dark" else None,
        }
    ]

    for si, (stype, chunk) in enumerate(zip(scene_types, chunks)):
        s_start = round(2.0 + si * beat, 1)
        s_end = round(2.0 + (si + 1) * beat, 1)

        if stype == "card":
            scenes.append({
                "type": "card",
                "start": s_start, "end": s_end,
                "title": _pick_accent(chunk[0]).title() if chunk else "Key Points",
                "items": [
                    {"num": f"{j+1:02d}", "text": sent, "accent": _pick_accent(sent)}
                    for j, sent in enumerate(chunk[:5])
                ],
            })
        elif stype == "checklist":
            scenes.append({
                "type": "checklist",
                "start": s_start, "end": s_end,
                "title": "Key Takeaways",
                "items": [{"text": sent} for sent in chunk[:5]],
            })
        elif stype == "stats" or stype == "meter_or_stats":
            # Extract any numbers from sentences, or use sentence fragments as stat labels
            items = []
            for sent in chunk[:3]:
                import re
                nums = re.findall(r'[\d]+[%+xX]?|[$€£][\d,.]+', sent)
                num = nums[0] if nums else _pick_accent(sent).upper()
                label = _pick_accent(sent) if nums else sent[:20]
                items.append({"number": num, "label": label})
            if not items:
                items = [{"number": "✓", "label": sent[:18]} for sent in chunk[:3]]
            scenes.append({
                "type": "stats",
                "start": s_start, "end": s_end,
                "items": items,
            })
        elif stype == "pillars":
            icons = ["🔍", "📚", "🚀", "💡", "⚡"]
            scenes.append({
                "type": "pillars",
                "start": s_start, "end": s_end,
                "items": [
                    {"icon": icons[j % len(icons)], "title": _pick_accent(sent).title(), "subtitle": sent[:30]}
                    for j, sent in enumerate(chunk[:3])
                ],
            })
        elif stype == "workflow":
            scenes.append({
                "type": "workflow",
                "start": s_start, "end": s_end,
                "title": "How It Works",
                "steps": [{"text": sent[:45]} for sent in chunk[:4]],
            })

    # Kinetic closing
    # Split last sentence into 2-3 word-by-word segments
    if len(closing_words) <= 4:
        kw = [{"text": " ".join(closing_words), "accent": True}]
    else:
        mid = len(closing_words) // 2
        kw = [
            {"text": " ".join(closing_words[:mid]), "accent": False},
            {"text": " ".join(closing_words[mid:]), "accent": True},
        ]

    kinetic_start = round(2.0 + len(scene_types) * beat, 1)
    scenes.append({
        "type": "kinetic",
        "start": kinetic_start, "end": endcard_start,
        "words": kw,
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
    """Inject REEL_DATA into an HTML template by setting window.REEL_DATA before the template script."""
    template = Path(template_path).read_text()

    data_injection = f"window.REEL_DATA = {json.dumps(reel_data, indent=2)};"
    inject_script = f"<script>\n{data_injection}\n</script>\n"

    if '<script src="https://cdn.jsdelivr.net/npm/gsap' in template:
        template = template.replace(
            '<script src="https://cdn.jsdelivr.net/npm/gsap',
            inject_script + '<script src="https://cdn.jsdelivr.net/npm/gsap'
        )
    else:
        template = template.replace('</head>', inject_script + '</head>')

    Path(output_html).write_text(template)
    print(f"  [inject] Wrote {output_html}")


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
        if not run_step("Voice Generation", voice_cmd):
            if args.voice_engine == "f5":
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
        run_step("Word Timestamps", ts_cmd)

    # Step 3: Build visuals
    if args.reel_data:
        reel_data = json.loads(Path(args.reel_data).read_text())
    else:
        reel_data = generate_reel_data(topic, args.duration, args.style, script_text)

    print(f"[STEP] Building visual composition ({len(reel_data.get('scenes', []))} scenes)", flush=True)

    if Path(timestamps_path).exists():
        ts_data = json.loads(Path(timestamps_path).read_text())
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
            "--duration", str(args.duration),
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
