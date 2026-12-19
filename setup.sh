#!/bin/bash
# Setup script for Claude_influence v2 — HyperFrames + GSAP integration
# Usage: cd /Users/aaryantiwari/Desktop/My_Folder/Claude_influence && bash setup.sh

set -e
PROJ_DIR="$(cd "$(dirname "$0")" && pwd)"
echo "=== Claude_influence v2 Setup ==="
echo "Project: $PROJ_DIR"

# Create Python venv
echo ""
echo "[1/5] Creating Python virtual environment..."
python3 -m venv "$PROJ_DIR/venv"
source "$PROJ_DIR/venv/bin/activate"

# Install Python dependencies
echo "[2/5] Installing Python packages..."
pip install --upgrade pip
pip install edge-tts openai-whisper
pip install google-generativeai || echo "NOTE: google-generativeai not installed. AI script generation will be unavailable."

# Try f5-tts-mlx (requires Apple Silicon)
echo "[3/5] Installing f5-tts-mlx (Apple Silicon voice cloning)..."
pip install f5-tts-mlx || echo "WARNING: f5-tts-mlx failed to install. Voice cloning won't work, but edge-tts will."

# Install Node.js deps — HyperFrames + Puppeteer fallback
echo "[4/5] Installing Node.js packages (HyperFrames + Puppeteer)..."
cd "$PROJ_DIR"
npm install

# Verify HyperFrames
echo "[5/5] Verifying HyperFrames installation..."
npx --yes hyperframes@0.10.49 --version || echo "WARNING: HyperFrames CLI check failed. Rendering will fall back to Puppeteer."

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To launch the Studio GUI:"
echo "  Double-click Claude_Influence.command in Finder"
echo "  Or run: python scripts/server.py"
echo ""
echo "Pipeline commands:"
echo "  Full pipeline:     python scripts/pipeline.py --topic 'Your Topic' --duration 30 --style light"
echo "  Voice (edge-tts):  python scripts/voice_gen.py --engine edge --script 'Hello world'"
echo "  Voice (clone):     python scripts/voice_gen.py --engine f5 --script 'Hello world'"
echo "  Timestamps:        python scripts/timestamps.py voice.wav"
echo "  Render:            python scripts/render.py --project projects/my-reel"
echo ""
echo "HyperFrames commands (run from a project directory):"
echo "  Preview:           npm run dev"
echo "  Lint/check:        npm run check"
echo "  Snapshot frames:   npm run snapshot -- --at 1,5,10,20,25"
echo "  Render to MP4:     npm run render"
echo "  Share for review:  npm run share"
echo ""
echo "To activate the venv: source venv/bin/activate"
