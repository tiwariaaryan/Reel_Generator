---
description: Master visual, caption, transition, and audio style sheet for all vertical reels.
trigger: always_on
---

# Master Reel Style Sheet

Every vertical reel must follow these specifications, derived from the 3 reference reels in Style/.

## 1. Format & Canvas
- **Aspect Ratio:** 9:16 vertical, 1080x1920, 30 fps, H.264 (yuv420p), AAC 44.1kHz stereo
- **Safe Zones:** Central 80% width, 12%-82% height (avoid top status bar and bottom Instagram/Shorts UI)

## 2. Colour Palettes (2 Modes)

### Light Editorial UI (Default)
- Background: Warm off-white #F7F5F0 / #FBF7F2
- Card Surface: White #FFFFFF, 16-20px border radius, 1px solid #E5E7EB, soft shadow
- Primary Text: #111111 | Muted: #6B7280
- Accents: Coral #E84C42, Emerald #2EA067, Amber #E66A2C, Blue #2563EB

### Dark Tech Grid (Dev/Terminal Topics)
- Background: Deep #090B10 with subtle perspective grid and radial glow
- Card Surface: #111622 with 1px solid rgba(255,255,255,0.12)
- Primary Text: #FFFFFF | Highlight: #FACC15
- Accents: Cyan #2563EB, Emerald #10B981, Crimson #EF4444

## 3. Typography
- **Primary:** Inter, Plus Jakarta Sans, or SF Pro Display
- **Weight:** Bold/ExtraBold (700-800) for hooks/headers, Regular/Medium (400-500) for body
- **Emphasis:** Italic serif (Instrument Serif / Playfair Display Italic) in Light mode, uppercase bold pills in Dark mode
- **Numbers:** Oversized bold 48-72px in accent colour

## 4. Layout, Pacing & Transitions
### Structure (30s reel)
1. **Hook (0.0s-2.5s):** Bold 3-6 word headline + visual anchor
2. **Body Beats (2.5s-24.0s):** 4-6 structured beats (~3s each) - lists, metrics, code, steps
3. **End-Card (24.0s-30.0s):** Darkened overlay with @zerolatency.ai CTA

### Transitions
- Smooth spring/cubic-bezier (200-350ms) card scale-up, slide-in, list-to-detail expansion
- Sync beat changes to voiceover phrases
- No jarring hard cuts

## 5. Captions
- **Chunking:** 1-4 words per beat, synced to Whisper word timestamps
- **Position:** Lower-third safe zone (74%-82% height), never overlapping cards
- **Light mode:** Bold dark sans-serif (#111) with optional italic serif emphasis, cream/white pill
- **Dark mode:** Bold uppercase white, active word in #FACC15 or black-on-white pill

## 6. Sound & Loudness
- **Target:** -14.0 LUFS integrated, -1.0 dBTP true peak max
- **Voice:** Clear, well-paced, trimmed of dead air
- **SFX:** -18 to -14 dB relative to voice on transitions
- **BGM:** -24 to -28 dB below voiceover, fade in/out
