#!/usr/bin/env python3
"""
Render HTML compositions to video using HyperFrames.
Falls back to Puppeteer frame-capture if HyperFrames is unavailable.

Usage:
  python render.py --html templates/kinetic-light.html --output video.mp4 --duration 30
  python render.py --project projects/my-reel --output video.mp4
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def find_npx():
    for cmd in ["npx", "/opt/homebrew/bin/npx", "/usr/local/bin/npx"]:
        try:
            subprocess.run([cmd, "--version"], capture_output=True, check=True)
            return cmd
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None


def find_node():
    for cmd in ["node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]:
        try:
            subprocess.run([cmd, "--version"], capture_output=True, check=True)
            return cmd
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    return None


def render_with_hyperframes(project_dir: str, output_path: str):
    """Render using HyperFrames CLI — deterministic, frame-perfect."""
    npx = find_npx()
    if not npx:
        return False

    print(f"[render] Using HyperFrames renderer", flush=True)
    print(f"[render] Project: {project_dir}", flush=True)

    result = subprocess.run(
        [npx, "--yes", "hyperframes@0.10.49", "render"],
        capture_output=True, text=True, timeout=600,
        cwd=project_dir
    )

    if result.returncode != 0:
        print(f"[render] HyperFrames error:\n{result.stderr[-500:]}", file=sys.stderr)
        return False

    # Search ONLY inside the project directory and its renders/ subfolder
    # NEVER search export/ — that contains previously finished videos
    proj_name = Path(project_dir).name
    search_dirs = [
        Path(project_dir) / "renders",
        Path(project_dir),
    ]

    rendered = None
    for search_dir in search_dirs:
        if not search_dir.exists():
            continue
        for pattern in [f"{proj_name}*.mp4", "*.mp4"]:
            candidates = [f for f in search_dir.glob(pattern) if f.name != "final.mp4"]
            candidates = sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)
            if candidates:
                rendered = candidates[0]
                break
        if rendered:
            break

    if rendered and str(rendered.resolve()) != str(Path(output_path).resolve()):
        shutil.copy2(str(rendered), output_path)
        print(f"[render] Found render: {rendered}", flush=True)

    if Path(output_path).exists():
        size_kb = os.path.getsize(output_path) // 1024
        print(f"[render] Output: {output_path} ({size_kb}KB)")
        return True

    print("[render] HyperFrames render completed but output not found", file=sys.stderr)
    return False

    print("[render] HyperFrames render completed but output not found", file=sys.stderr)
    return False


def setup_hyperframes_project(html_path: str, duration: float = 30) -> str:
    """Create a temporary HyperFrames project structure from an HTML template."""
    project_dir = tempfile.mkdtemp(prefix="hf-render-")

    shutil.copy2(html_path, os.path.join(project_dir, "index.html"))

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
    with open(os.path.join(project_dir, "hyperframes.json"), 'w') as f:
        json.dump(hf_config, f, indent=2)

    proj_name = Path(html_path).stem
    meta = {"id": proj_name, "name": proj_name}
    with open(os.path.join(project_dir, "meta.json"), 'w') as f:
        json.dump(meta, f, indent=2)

    pkg = {
        "name": proj_name,
        "private": True,
        "type": "module",
        "scripts": {
            "dev": "npx --yes hyperframes@0.10.49 preview",
            "check": "npx --yes hyperframes@0.10.49 check",
            "render": "npx --yes hyperframes@0.10.49 render"
        }
    }
    with open(os.path.join(project_dir, "package.json"), 'w') as f:
        json.dump(pkg, f, indent=2)

    assets_dir = os.path.join(project_dir, "assets", "brand")
    os.makedirs(assets_dir, exist_ok=True)
    brand_src = BASE_DIR / "assets" / "brand"
    if brand_src.exists():
        for item in brand_src.iterdir():
            dest = Path(assets_dir) / item.name
            if item.is_file():
                shutil.copy2(str(item), str(dest))
            elif item.is_dir():
                shutil.copytree(str(item), str(dest), dirs_exist_ok=True)

    export_dir = os.path.join(project_dir, "..", "export")
    os.makedirs(export_dir, exist_ok=True)

    return project_dir


def render_with_puppeteer(html_path: str, output_path: str, duration: float = 30,
                          fps: int = 30, width: int = 1080, height: int = 1920):
    """Fallback: Puppeteer frame-by-frame capture + FFmpeg encode."""
    node = find_node()
    if not node:
        print("Error: Node.js not found", file=sys.stderr)
        sys.exit(1)

    total_frames = int(duration * fps)

    with tempfile.TemporaryDirectory() as tmpdir:
        frames_dir = os.path.join(tmpdir, "frames")
        os.makedirs(frames_dir)

        capture_script = f"""
const puppeteer = require('puppeteer');
const path = require('path');

(async () => {{
    let browser;
    try {{
        browser = await puppeteer.launch({{
            headless: 'new',
            args: ['--no-sandbox', '--disable-setuid-sandbox',
                   '--disable-dev-shm-usage', '--disable-gpu']
        }});
    }} catch (e) {{
        const pCore = require('puppeteer-core');
        const chromePaths = [
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
            '/Applications/Chromium.app/Contents/MacOS/Chromium',
        ];
        let chromePath = null;
        for (const p of chromePaths) {{
            try {{ require('fs').accessSync(p); chromePath = p; break; }} catch {{}}
        }}
        if (!chromePath) {{
            console.error('No Chrome/Chromium found.');
            process.exit(1);
        }}
        browser = await pCore.launch({{
            executablePath: chromePath,
            headless: 'new',
            args: ['--no-sandbox', '--disable-setuid-sandbox']
        }});
    }}

    const page = await browser.newPage();
    await page.setViewport({{ width: {width}, height: {height}, deviceScaleFactor: 1 }});

    const htmlPath = path.resolve('{html_path}');
    await page.goto('file://' + htmlPath, {{ waitUntil: 'networkidle0', timeout: 30000 }});
    await page.evaluate(() => document.fonts.ready);
    await new Promise(r => setTimeout(r, 500));

    const totalFrames = {total_frames};
    const fps = {fps};

    for (let i = 0; i < totalFrames; i++) {{
        const time = i / fps;
        await page.evaluate((t) => {{
            if (window.setTime) window.setTime(t);
            else if (window.setFrame) window.setFrame(Math.floor(t * {fps}));
        }}, time);

        await new Promise(r => setTimeout(r, 16));

        const frameNum = String(i).padStart(6, '0');
        await page.screenshot({{
            path: `{frames_dir}/frame_${{frameNum}}.png`,
            type: 'png',
            omitBackground: false
        }});

        if (i % 30 === 0) {{
            const pct = ((i / totalFrames) * 100).toFixed(0);
            process.stderr.write(`\\r  [render] ${{pct}}% (${{i}}/${{totalFrames}} frames)`);
        }}
    }}

    process.stderr.write('\\n');
    await browser.close();
    console.log('FRAMES_DONE');
}})();
"""

        script_path = os.path.join(tmpdir, "capture.js")
        with open(script_path, 'w') as f:
            f.write(capture_script)

        print(f"[render] Puppeteer fallback: capturing {total_frames} frames at {fps}fps...")
        env = os.environ.copy()
        env["NODE_PATH"] = str(BASE_DIR / "node_modules")

        result = subprocess.run(
            [node, script_path],
            capture_output=True, text=True, timeout=600,
            cwd=str(BASE_DIR), env=env
        )

        if "FRAMES_DONE" not in result.stdout:
            print(f"[render] Error:\n{result.stderr[-500:]}", file=sys.stderr)
            sys.exit(1)

        print(f"[render] Encoding to H.264...")
        subprocess.run([
            "ffmpeg", "-y",
            "-framerate", str(fps),
            "-i", f"{frames_dir}/frame_%06d.png",
            "-c:v", "libx264",
            "-pix_fmt", "yuv420p",
            "-preset", "medium",
            "-crf", "18",
            "-r", str(fps),
            output_path
        ], capture_output=True, check=True)

        print(f"[render] Output: {output_path}")


def render_html_to_video(html_path: str, output_path: str, duration: float = 30,
                         fps: int = 30, width: int = 1080, height: int = 1920,
                         project_dir: str = None):
    """Render HTML to video. Tries HyperFrames first, falls back to Puppeteer."""

    if project_dir and Path(project_dir).is_dir():
        if render_with_hyperframes(project_dir, output_path):
            return

    npx = find_npx()
    if npx:
        tmp_project = setup_hyperframes_project(html_path, duration)
        try:
            if render_with_hyperframes(tmp_project, output_path):
                return
        finally:
            shutil.rmtree(tmp_project, ignore_errors=True)

    print("[render] HyperFrames unavailable, using Puppeteer fallback")
    render_with_puppeteer(html_path, output_path, duration, fps, width, height)


def main():
    parser = argparse.ArgumentParser(description="Render HTML animation to video")
    parser.add_argument("--html", help="Path to HTML template")
    parser.add_argument("--project", help="Path to HyperFrames project directory")
    parser.add_argument("--output", "-o", default="render.mp4", help="Output MP4 path")
    parser.add_argument("--duration", type=float, default=30, help="Duration in seconds")
    parser.add_argument("--fps", type=int, default=30, help="Frames per second")
    parser.add_argument("--width", type=int, default=1080)
    parser.add_argument("--height", type=int, default=1920)
    args = parser.parse_args()

    if args.project:
        project_dir = Path(args.project)
        html_path = str(project_dir / "index.html")
        if not project_dir.exists():
            print(f"Error: Project directory {args.project} not found", file=sys.stderr)
            sys.exit(1)
        render_html_to_video(html_path, args.output, args.duration, args.fps,
                             args.width, args.height, project_dir=str(project_dir))
    elif args.html:
        if not Path(args.html).exists():
            print(f"Error: {args.html} not found", file=sys.stderr)
            sys.exit(1)
        render_html_to_video(args.html, args.output, args.duration, args.fps,
                             args.width, args.height)
    else:
        print("Error: provide --html or --project", file=sys.stderr)
        sys.exit(1)

    if Path(args.output).exists():
        info = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration,size",
             "-of", "json", args.output],
            capture_output=True, text=True
        )
        if info.returncode == 0:
            d = json.loads(info.stdout)["format"]
            print(f"[done] Duration: {float(d['duration']):.1f}s, Size: {int(d['size'])//1024}KB")


if __name__ == "__main__":
    main()
