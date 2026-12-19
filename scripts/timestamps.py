#!/usr/bin/env python3
"""
Extract word-level timestamps from audio using Whisper.
Outputs JSON with start/end time per word for caption sync.

Usage:
  python timestamps.py voice.wav --output timestamps.json
  python timestamps.py voice.wav --model base  (faster, less accurate)
  python timestamps.py voice.wav --model small (default, good balance)
"""

import argparse
import json
import sys
from pathlib import Path


def extract_timestamps(audio_path: str, model_name: str = "base", language: str = None):
    import whisper

    print(f"[whisper] Loading model '{model_name}'...")
    model = whisper.load_model(model_name)

    print(f"[whisper] Transcribing: {audio_path}")
    result = model.transcribe(
        audio_path,
        word_timestamps=True,
        language=language,
    )

    words = []
    for segment in result.get("segments", []):
        for word_info in segment.get("words", []):
            words.append({
                "word": word_info["word"].strip(),
                "start": round(word_info["start"], 3),
                "end": round(word_info["end"], 3),
            })

    caption_chunks = []
    chunk_words = []
    chunk_start = None

    for w in words:
        if chunk_start is None:
            chunk_start = w["start"]
        chunk_words.append(w["word"])

        if len(chunk_words) >= 3 or w["word"].endswith(('.', '!', '?', ',')):
            caption_chunks.append({
                "text": " ".join(chunk_words),
                "start": round(chunk_start, 3),
                "end": round(w["end"], 3),
            })
            chunk_words = []
            chunk_start = None

    if chunk_words:
        caption_chunks.append({
            "text": " ".join(chunk_words),
            "start": round(chunk_start, 3),
            "end": round(words[-1]["end"], 3),
        })

    return {
        "full_text": result["text"].strip(),
        "language": result.get("language", "en"),
        "duration": round(words[-1]["end"], 3) if words else 0,
        "words": words,
        "caption_chunks": caption_chunks,
    }


def main():
    parser = argparse.ArgumentParser(description="Extract word timestamps with Whisper")
    parser.add_argument("audio", help="Path to audio file")
    parser.add_argument("--output", "-o", help="Output JSON path (default: <audio>.timestamps.json)")
    parser.add_argument("--model", default="base", choices=["tiny", "base", "small", "medium"])
    parser.add_argument("--language", default=None, help="Language code (auto-detect if omitted)")
    args = parser.parse_args()

    audio_path = Path(args.audio)
    if not audio_path.exists():
        print(f"Error: {audio_path} not found", file=sys.stderr)
        sys.exit(1)

    output_path = args.output or str(audio_path.with_suffix('.timestamps.json'))

    result = extract_timestamps(str(audio_path), args.model, args.language)

    with open(output_path, 'w') as f:
        json.dump(result, f, indent=2, ensure_ascii=False)

    print(f"[done] {len(result['words'])} words, {len(result['caption_chunks'])} caption chunks")
    print(f"[done] Duration: {result['duration']:.1f}s | Output: {output_path}")

    print(f"\nFull text: {result['full_text'][:100]}...")
    print(f"\nFirst 5 caption chunks:")
    for chunk in result['caption_chunks'][:5]:
        print(f"  [{chunk['start']:.1f}s - {chunk['end']:.1f}s] {chunk['text']}")


if __name__ == "__main__":
    main()
