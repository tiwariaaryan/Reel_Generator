#!/usr/bin/env python3
"""
Voice generation with prosody control.
Supports edge-tts (free Microsoft Neural) and f5-tts-mlx (local voice clone).

Usage:
  python voice_gen.py --engine edge --voice en-US-GuyNeural --script "Your text here" --output voice.wav
  python voice_gen.py --engine f5 --script "Your text here" --output voice.wav
  python voice_gen.py --engine edge --voice en-US-GuyNeural --script "Your text" --prosody energetic
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets" / "brand"
VOICE_HYPE_REF = ASSETS_DIR / "voice-hype.wav"
VOICE_EN_REF = ASSETS_DIR / "voice-en.wav"

VOICE_REF_TRANSCRIPT = (
    "Hey everyone, I am Aaryan. Let us move forward to introduce into the "
    "Generative AI and Agentic AI domain. Let us explore little more into "
    "the field of Generative AI."
)

PROSODY_PRESETS = {
    "neutral": {"rate": "+0%", "pitch": "+0Hz"},
    "energetic": {"rate": "+8%", "pitch": "+15Hz"},
    "calm": {"rate": "-5%", "pitch": "-5Hz"},
    "dramatic": {"rate": "-10%", "pitch": "+10Hz"},
    "hype": {"rate": "+12%", "pitch": "+20Hz"},
}

def _resolve_f5_python() -> str:
    """Resolve Python executable for f5-tts-mlx.
    The main venv uses Python 3.14 which is incompatible with MLX.
    Prefer the Influence .venv-voice (Python 3.13) which works."""
    candidates = [
        os.environ.get("F5_PYTHON", ""),
        str(BASE_DIR.parent / "Influence" / ".venv-voice" / "bin" / "python"),
        str(BASE_DIR / ".venv-voice" / "bin" / "python"),
    ]
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    return sys.executable


def _get_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True
    )
    if result.returncode == 0 and result.stdout.strip():
        return float(result.stdout.strip())
    return 0.0


async def generate_edge_tts(text: str, voice: str, output_path: str, prosody: str = "energetic"):
    import edge_tts

    preset = PROSODY_PRESETS.get(prosody, PROSODY_PRESETS["energetic"])
    communicate = edge_tts.Communicate(text, voice, rate=preset["rate"], pitch=preset["pitch"])
    await communicate.save(output_path)
    print(f"[edge-tts] Generated: {output_path} (voice={voice}, prosody={prosody})")


def generate_f5_tts(text: str, output_path: str, ref_audio: str = None, cfg_strength: float = 2.0):
    """Generate voice using f5-tts-mlx — full script in one call."""
    if ref_audio is None:
        ref_audio = str(VOICE_HYPE_REF)

    f5_python = _resolve_f5_python()

    # Write script to a temp file to avoid shell escaping issues
    with tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False) as sf:
        sf.write(text)
        script_file = sf.name

    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as pf:
        pf.write(f"""
import json

# Read script from file to avoid escaping issues
with open({json.dumps(script_file)}) as f:
    script_text = f.read().strip()

# Fix f5-tts-mlx 0.2.6 + mlx 0.33.0 incompatibility where cfm.py passes 0-D mx.array inside shape tuple
import mlx.core as mx
_orig_normal = mx.random.normal
def _safe_normal(*args, **kwargs):
    if args and isinstance(args[0], (tuple, list)):
        s = tuple(int(x.item()) if hasattr(x, "item") else int(x) for x in args[0])
        args = (s,) + args[1:]
    elif isinstance(kwargs.get("shape"), (tuple, list)):
        kwargs["shape"] = tuple(int(x.item()) if hasattr(x, "item") else int(x) for x in kwargs["shape"])
    return _orig_normal(*args, **kwargs)
mx.random.normal = _safe_normal

from f5_tts_mlx.generate import generate

generate(
    generation_text=script_text,
    ref_audio_path={json.dumps(ref_audio)},
    ref_audio_text={json.dumps(VOICE_REF_TRANSCRIPT)},
    cfg_strength={cfg_strength},
    steps=20,
    output_path={json.dumps(output_path)},
    sway_sampling_coef=-1.0,
)
print("F5_DONE")
""")
        py_file = pf.name

    try:
        print(f"[f5-tts] Generating full script ({len(text.split())} words, timeout=900s)...", flush=True)
        process = subprocess.Popen(
            [f5_python, "-u", py_file],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            cwd=str(BASE_DIR),
        )
        output_lines = []
        for line in process.stdout:
            line = line.rstrip()
            if line:
                print(f"  [f5-tts] {line}", flush=True)
                output_lines.append(line)
        process.wait(timeout=900)

        if "F5_DONE" in "\n".join(output_lines) and os.path.exists(output_path):
            dur = _get_duration(output_path)
            print(f"[f5-tts] Generated: {output_path} ({dur:.1f}s)", flush=True)
            return True
        else:
            tail = "\n".join(output_lines[-10:])
            print(f"[f5-tts] Generation failed:\n{tail}", file=sys.stderr, flush=True)
            return False
    except subprocess.TimeoutExpired:
        process.kill()
        print("[f5-tts] Timed out after 900s", file=sys.stderr, flush=True)
        return False
    except Exception as e:
        print(f"[f5-tts] Error: {e}", file=sys.stderr, flush=True)
        return False
    finally:
        Path(script_file).unlink(missing_ok=True)
        Path(py_file).unlink(missing_ok=True)


def post_process_voice(input_path: str, output_path: str):
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-af", ",".join([
            "highpass=f=80",
            "acompressor=threshold=-20dB:ratio=3:attack=5:release=50:makeup=2dB",
            "equalizer=f=3000:width_type=o:width=1.5:g=2.5",
            "equalizer=f=200:width_type=o:width=1:g=1",
            "loudnorm=I=-14:TP=-1:LRA=11",
        ]),
        "-ar", "44100", "-ac", "2",
        "-c:a", "pcm_s16le",
        output_path
    ]
    subprocess.run(cmd, capture_output=True, check=True)
    print(f"[post-process] Processed: {output_path} (44.1kHz stereo, -14 LUFS)")


def main():
    parser = argparse.ArgumentParser(description="Generate voice with prosody control")
    parser.add_argument("--engine", choices=["edge", "f5"], default="edge")
    parser.add_argument("--voice", default="en-US-GuyNeural", help="edge-tts voice name")
    parser.add_argument("--script", help="Text to speak")
    parser.add_argument("--script-file", help="File containing text to speak")
    parser.add_argument("--output", default="voice_raw.wav", help="Output file path")
    parser.add_argument("--prosody", default="energetic", choices=list(PROSODY_PRESETS.keys()))
    parser.add_argument("--ref-audio", help="Reference audio for f5-tts (default: voice-hype.wav)")
    parser.add_argument("--cfg-strength", type=float, default=2.0, help="f5-tts cfg_strength")
    parser.add_argument("--no-post-process", action="store_true", help="Skip post-processing")
    parser.add_argument("--strict-voice", action="store_true", help="Fail instead of falling back to Edge TTS if f5 fails")
    parser.add_argument("--target-duration", type=float, default=0, help="Expected duration for validation")
    args = parser.parse_args()

    text = args.script
    if args.script_file:
        text = Path(args.script_file).read_text().strip()
    if not text:
        print("Error: provide --script or --script-file", file=sys.stderr)
        sys.exit(1)

    output = Path(args.output)
    raw_output = output.with_suffix('.raw.wav') if not args.no_post_process else output

    success = False

    if args.engine == "f5":
        ref = args.ref_audio or str(VOICE_HYPE_REF)
        success = generate_f5_tts(text, str(raw_output), ref, args.cfg_strength)

        # Duration check — if audio is too short, it's broken
        if success:
            dur = _get_duration(str(raw_output))
            word_count = len(text.split())
            min_expected = word_count / 4.0  # ~4 words/sec is very fast speech
            if dur < min_expected:
                print(f"[f5-tts] Audio too short ({dur:.1f}s for {word_count} words, expected ≥{min_expected:.0f}s)", flush=True)
                success = False

        if not success:
            raw_output.unlink(missing_ok=True)
            if args.strict_voice:
                print(
                    "[f5-tts] Strict voice mode enabled — aborting instead of falling back to AI voice. "
                    "Ensure f5-tts-mlx works in your Python environment (Python 3.13 + MLX Metal).",
                    file=sys.stderr,
                    flush=True,
                )
                sys.exit(1)
            print(f"[f5-tts] Falling back to Edge TTS (en-US-GuyNeural)", flush=True)
            asyncio.run(generate_edge_tts(text, "en-US-GuyNeural", str(raw_output), args.prosody))
    else:
        asyncio.run(generate_edge_tts(text, args.voice, str(raw_output), args.prosody))

    if not args.no_post_process:
        post_process_voice(str(raw_output), str(output))
        raw_output.unlink(missing_ok=True)

    dur = _get_duration(str(output))
    print(f"[done] Duration: {dur:.1f}s | File: {output}")


if __name__ == "__main__":
    main()
