---
description: Personal brand identity, Instagram end-card (@zerolatency.ai), and voice rules for all reels.
trigger: always_on
---

# Brand Identity & Personal Voice Rule

Every reel must use Aaryan's voice (cloned or styled), natural speaking cadence, and @zerolatency.ai Instagram end-card.

## 1. Channel & Instagram End-Card (2.5s-3.5s at end of every reel)
- **Display Name:** Aaryan
- **Instagram Handle:** @zerolatency.ai
- **Profile Picture (DP):** assets/brand/dp.jpg
- **End-Card Layout:** Darkened overlay (rgba(17, 17, 17, 0.92)) with clean Instagram profile card:
  - Circular DP (border-radius: 50%, subtle border)
  - Display Name (Aaryan) + Handle (@zerolatency.ai)
  - High-contrast "Follow" button pill (#E66A2C / #2563EB)
  - Optional motto: "Exploring the AI revolution, simplifying complex technologies, and sharing what matters for the future."

## 2. Voice Generation (100% Free & Local)

### Option A: edge-tts (Best prosody, free Microsoft Neural voices)
- **Recommended voices:**
  - en-US-GuyNeural (energetic, podcast-style)
  - en-US-AndrewMultilingualNeural (confident, clear)
  - en-IN-PrabhatNeural (Indian English, natural)
  - hi-IN-MadhurNeural (Hindi, warm)
- **SSML prosody control:** Use pitch, rate, emphasis, and break tags for natural modulation
- **Run:** `python scripts/voice_gen.py --engine edge --voice en-US-GuyNeural --script "text"`

### Option B: f5-tts-mlx (Aaryan's cloned voice, local Apple Silicon)
- **Reference Audio:** assets/brand/voice-hype.wav (24kHz mono, 11.5s energetic sample)
- **Reference Transcript:** "Hey everyone, I am Aaryan. Let us move forward to introduce into the Generative AI and Agentic AI domain. Let us explore little more into the field of Generative AI."
- **Settings:** cfg_strength=2.0, sentence-by-sentence generation
- **Run:** `python scripts/voice_gen.py --engine f5 --script "text"`

### Post-Processing (applied to ALL voice output)
- FFmpeg chain: highpass(80Hz) -> compressor -> EQ(3kHz boost) -> loudnorm(-14 LUFS)
- Output: 44.1kHz stereo WAV, -14.0 LUFS, -1.0 dBTP max

## 3. Audio Mix
- **BGM:** assets/brand/bgm/tech-beat.wav (volume=0.14, fade in/out)
- **SFX:** assets/brand/sfx/pop.wav on transitions, tick.wav on checklist ticks
- **SFX Level:** -18 to -14 dB relative to voice
- **BGM Level:** -24 to -28 dB below voiceover

## 4. Aaryan's Tone & Speaking Style
- **Natural Pace:** 145-150 WPM (~2.4-2.5 words/second). Write ~70-75 words for a 30s reel.
- **Tone:** Direct, practical, zero-fluff. Crisp contrast hooks, short declarative sentences, clear actionable takeaways.
- **Language:** Pure English for global/technical, conversational Hinglish for Indian-tech audience.
