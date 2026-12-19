#!/usr/bin/env python3
"""
Voice generation with prosody control.
Supports edge-tts (free Microsoft Neural) and f5-tts-mlx (local voice clone).

Usage:
  python voice_gen.py --engine edge --voice en-US-GuyNeural --script "Your text here" --output voice.wav
  python voice_gen.py --engine edge --voice en-US-GuyNeural --script-file script.txt --output voice.wav
  python voice_gen.py --engine f5 --script "Your text here" --output voice.wav
  python voice_gen.py --engine edge --voice en-US-GuyNeural --script "Your text" --prosody energetic
"""

import argparse
import asyncio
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

RECOMMENDED_VOICES = {
    "guy": "en-US-GuyNeural",
    "andrew": "en-US-AndrewMultilingualNeural",
    "prabhat": "en-IN-PrabhatNeural",
    "madhur": "hi-IN-MadhurNeural",
    "ava": "en-US-AvaMultilingualNeural",
}


def add_ssml_prosody(text: str, prosody: str = "energetic") -> str:
    preset = PROSODY_PRESETS.get(prosody, PROSODY_PRESETS["energetic"])
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    ssml_parts = []

    for i, sentence in enumerate(sentences):
        sentence = sentence.strip()
        if not sentence:
            continue

        words = sentence.split()
        emphasis_words = set()
        for j, word in enumerate(words):
            clean = re.sub(r'[^\w]', '', word)
            if clean.isupper() and len(clean) > 1:
                emphasis_words.add(j)
            elif word.startswith('*') and word.endswith('*'):
                emphasis_words.add(j)

        marked_words = []
        for j, word in enumerate(words):
            if j in emphasis_words:
                clean = word.strip('*')
                marked_words.append(f'<emphasis level="strong">{clean}</emphasis>')
            else:
                marked_words.append(word)

        marked_sentence = ' '.join(marked_words)

        if i == 0:
            ssml_parts.append(
                f'<prosody rate="{preset["rate"]}" pitch="+{abs(int(preset["pitch"].replace("Hz","").replace("+","")))+5}Hz">'
                f'{marked_sentence}</prosody>'
            )
        elif sentence.endswith('?'):
            ssml_parts.append(
                f'<prosody rate="-3%" pitch="+20Hz">{marked_sentence}</prosody>'
            )
        elif sentence.endswith('!'):
            ssml_parts.append(
                f'<prosody rate="+5%" pitch="+15Hz">{marked_sentence}</prosody>'
            )
        else:
            rate_var = "+3%" if i % 2 == 0 else "-2%"
            pitch_var = f"+{5 + (i % 3) * 5}Hz"
            ssml_parts.append(
                f'<prosody rate="{rate_var}" pitch="{pitch_var}">{marked_sentence}</prosody>'
            )

        pause_ms = 350 if sentence.endswith('.') else 250 if sentence.endswith('!') else 400
        ssml_parts.append(f'<break time="{pause_ms}ms"/>')

    return '\n'.join(ssml_parts)


async def generate_edge_tts(text: str, voice: str, output_path: str, prosody: str = "energetic"):
    import edge_tts

    preset = PROSODY_PRESETS.get(prosody, PROSODY_PRESETS["energetic"])

    communicate = edge_tts.Communicate(
        text,
        voice,
        rate=preset["rate"],
        pitch=preset["pitch"],
    )
    await communicate.save(output_path)
    print(f"[edge-tts] Generated: {output_path} (voice={voice}, prosody={prosody})")


def generate_f5_tts(text: str, output_path: str, ref_audio: str = None, cfg_strength: float = 2.0):
    if ref_audio is None:
        ref_audio = str(VOICE_HYPE_REF)

    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    temp_parts = []

    with tempfile.TemporaryDirectory() as tmpdir:
        for i, sentence in enumerate(sentences):
            sentence = sentence.strip()
            if not sentence:
                continue
            part_path = os.path.join(tmpdir, f"part_{i:03d}.wav")

            cmd = [
                sys.executable, "-c",
                f"""
import sys
sys.path.insert(0, '.')
from f5_tts_mlx.generate import generate

generate(
    generation_text='''{sentence}''',
    ref_audio_path='{ref_audio}',
    ref_audio_text='''{VOICE_REF_TRANSCRIPT}''',
    cfg_strength={cfg_strength},
    output_path='{part_path}',
    sway_sampling_coef=-1.0,
)
"""
            ]

            try:
                subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120)
                if os.path.exists(part_path):
                    temp_parts.append(part_path)
                    print(f"  [f5-tts] Part {i+1}/{len(sentences)}: {sentence[:50]}...")
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
                print(f"  [f5-tts] Warning: Failed on part {i+1}: {e}", file=sys.stderr)
                continue

        if not temp_parts:
            print("[f5-tts] Error: No audio parts generated", file=sys.stderr)
            sys.exit(1)

        silence_path = os.path.join(tmpdir, "silence.wav")
        subprocess.run([
            "ffmpeg", "-y", "-f", "lavfi", "-i",
            "anullsrc=r=24000:cl=mono", "-t", "0.3",
            "-c:a", "pcm_s16le", silence_path
        ], capture_output=True)

        concat_list = os.path.join(tmpdir, "concat.txt")
        with open(concat_list, 'w') as f:
            for j, part in enumerate(temp_parts):
                f.write(f"file '{part}'\n")
                if j < len(temp_parts) - 1:
                    f.write(f"file '{silence_path}'\n")

        subprocess.run([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", concat_list, "-c:a", "pcm_s16le", output_path
        ], capture_output=True, check=True)

    print(f"[f5-tts] Generated: {output_path} ({len(temp_parts)} sentences)")


def post_process_voice(input_path: str, output_path: str):
    """Apply compression, EQ, and loudness normalization."""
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
    args = parser.parse_args()

    text = args.script
    if args.script_file:
        text = Path(args.script_file).read_text().strip()
    if not text:
        print("Error: provide --script or --script-file", file=sys.stderr)
        sys.exit(1)

    output = Path(args.output)
    raw_output = output.with_suffix('.raw.wav') if not args.no_post_process else output

    if args.engine == "edge":
        asyncio.run(generate_edge_tts(text, args.voice, str(raw_output), args.prosody))
    else:
        ref = args.ref_audio or str(VOICE_HYPE_REF)
        generate_f5_tts(text, str(raw_output), ref, args.cfg_strength)

    if not args.no_post_process:
        post_process_voice(str(raw_output), str(output))
        raw_output.unlink(missing_ok=True)

    duration_cmd = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(output)],
        capture_output=True, text=True
    )
    if duration_cmd.returncode == 0:
        dur = float(duration_cmd.stdout.strip())
        print(f"[done] Duration: {dur:.1f}s | File: {output}")


if __name__ == "__main__":
    main()
