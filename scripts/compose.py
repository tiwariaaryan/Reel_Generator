#!/usr/bin/env python3
"""
Final composition: mix voice + BGM + SFX + video into final reel.

Usage:
  python compose.py --video render.mp4 --voice voice.wav --output final.mp4
  python compose.py --video render.mp4 --voice voice.wav --bgm assets/brand/bgm/tech-beat.wav --output final.mp4
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS = BASE_DIR / "assets" / "brand"
BGM_DEFAULT = ASSETS / "bgm" / "tech-beat.wav"
SFX_POP = ASSETS / "sfx" / "pop.wav"
SFX_TICK = ASSETS / "sfx" / "tick.wav"


def get_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True
    )
    return float(result.stdout.strip()) if result.returncode == 0 else 0


def compose(video_path: str, voice_path: str, output_path: str,
            bgm_path: str = None, bgm_volume: float = 0.08,
            sfx_times: list = None, no_bgm: bool = False):
    """Mix voice + BGM + optional SFX onto video."""
    video_dur = get_duration(video_path)
    voice_dur = get_duration(voice_path)

    if no_bgm:
        bgm_path = None
    elif bgm_path is None:
        bgm_path = str(BGM_DEFAULT) if BGM_DEFAULT.exists() else None

    filter_parts = []
    inputs = ["-i", video_path, "-i", voice_path]
    stream_idx = 2

    voice_filter = "[1:a]loudnorm=I=-14:TP=-1:LRA=11[voice]"
    filter_parts.append(voice_filter)

    if bgm_path and Path(bgm_path).exists():
        inputs.extend(["-i", bgm_path])
        bgm_filter = (
            f"[{stream_idx}:a]"
            f"volume={bgm_volume},"
            f"afade=t=in:st=0:d=1.5,"
            f"afade=t=out:st={max(0, video_dur - 2):.3f}:d=2,"
            f"aloop=loop=-1:size=2e+09,"
            f"atrim=0:{video_dur}"
            f"[bgm]"
        )
        filter_parts.append(bgm_filter)
        stream_idx += 1
        mix_inputs = "[voice][bgm]"
        mix_count = 2
    else:
        mix_inputs = "[voice]"
        mix_count = 1

    sfx_entries = []
    if sfx_times:
        for sfx in sfx_times:
            sfx_file = str(SFX_POP) if sfx.get("type") == "pop" else str(SFX_TICK)
            if not Path(sfx_file).exists():
                continue
            inputs.extend(["-i", sfx_file])
            delay_ms = int(sfx["time"] * 1000)
            sfx_label = f"sfx{len(sfx_entries)}"
            filter_parts.append(
                f"[{stream_idx}:a]volume=0.3,adelay={delay_ms}|{delay_ms}[{sfx_label}]"
            )
            sfx_entries.append(f"[{sfx_label}]")
            stream_idx += 1
            mix_count += 1

    all_mix = mix_inputs + "".join(sfx_entries)
    filter_parts.append(
        f"{all_mix}amix=inputs={mix_count}:duration=longest:dropout_transition=2:normalize=0[audio]"
    )

    filter_complex = ";".join(filter_parts)

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", filter_complex,
        "-map", "0:v",
        "-map", "[audio]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
        "-t", str(video_dur),
        output_path
    ]

    print(f"[compose] Mixing: video({video_dur:.1f}s) + voice({voice_dur:.1f}s) + {'no BGM' if not bgm_path else 'BGM'} + {len(sfx_entries)} SFX")
    result = subprocess.run(cmd, capture_output=True, text=True)

    if result.returncode != 0:
        print(f"[compose] Error:\n{result.stderr[-500:]}", file=sys.stderr)
        sys.exit(1)

    final_dur = get_duration(output_path)
    size_kb = os.path.getsize(output_path) // 1024
    print(f"[compose] Output: {output_path} ({final_dur:.1f}s, {size_kb}KB)")


def main():
    parser = argparse.ArgumentParser(description="Compose final reel")
    parser.add_argument("--video", required=True, help="Video file (silent or with placeholder audio)")
    parser.add_argument("--voice", required=True, help="Voice audio file")
    parser.add_argument("--output", "-o", default="final.mp4", help="Output file")
    parser.add_argument("--bgm", help="Background music (default: assets/brand/bgm/tech-beat.wav)")
    parser.add_argument("--bgm-volume", type=float, default=0.08, help="BGM volume (0-1)")
    parser.add_argument("--sfx", help="JSON file with SFX timing [{type, time}, ...]")
    parser.add_argument("--no-bgm", action="store_true", help="Skip BGM")
    args = parser.parse_args()

    for f in [args.video, args.voice]:
        if not Path(f).exists():
            print(f"Error: {f} not found", file=sys.stderr)
            sys.exit(1)

    sfx_times = None
    if args.sfx and Path(args.sfx).exists():
        sfx_times = json.loads(Path(args.sfx).read_text())

    compose(args.video, args.voice, args.output, args.bgm, args.bgm_volume, sfx_times, no_bgm=args.no_bgm)


if __name__ == "__main__":
    main()
