# Claude Influence — Agent Instructions

This project generates vertical reels (1080x1920, 30fps) for @zerolatency.ai using HyperFrames + GSAP.

## Rules (always active)

Read `rules/brand-identity.md` and `rules/reel-style.md` before any video work. They are non-negotiable.

## Skill Routing

When generating a video, load skills based on the **quality tier** requested. Never skip Tier 1.

### Tier 1 — Quick (always load, every video)

Load these 5 skills for every video generation task:

1. `/hyperframes` — Build the HTML composition with `data-start`, `data-duration`, `class="clip"`, `window.__timelines` registration
2. `/gsap` — Use `power3.out` for entrances, `power2.in` for exits, `back.out(1.7)` for emphasis pops. No linear easing.
3. `/hyperframes-cli` — After writing HTML: `npx hyperframes check` (fix all errors), `npx hyperframes snapshot --at 1,5,15,25` (review frames), then `npx hyperframes render`
4. `/captions-overlay` — Captions are an OVERLAY on top of the film, not a reserved band. Use the drop/rail/embed model. Lower-third placement (74%-82% height).
5. `/ffmpeg` — Final loudness pass: normalize to -14.0 LUFS, -1.0 dBTP. Mix voice + BGM (vol 0.14) + SFX (-18 to -14 dB).

**Always-on visual rules (applied by templates automatically):**

- **Stacking accumulation** (`/motion-doctrine` + `/cut-the-curve` waterfall): Consecutive scenes are grouped into stacks of 3. Within a stack, each element enters and STAYS visible — the next element slides in below it. All 3 elements are visible simultaneously. After 3 beats, the entire stack fades out together and the next stack begins. This prevents text from flashing and disappearing.
- **No solo flash**: A scene must be visible for at least 1.0 second. No element should appear and vanish in under 0.5s.
- **Group exit only**: Individual scenes within a stack never fade out alone. Only the group wrapper exits.

### Tier 2 — Standard (load for published reels)

Load Tier 1 plus these 7 skills:

6. `/motion-doctrine` — GATEWAY skill. Load FIRST. The exit vector of one scene determines the entry vector of the next. All scenes must feel like one continuous camera move. No idle wobble — motion must PERFORM.
7. `/cut-the-curve` — Use velocity-matched transitions: zoom-through, inverse zoom-through, cut-the-curve, waterfall cut, rack-focus blur-cut. Use waterfall ENTRY for title cards. Use nudge curve (10/65/25 ratio) for group slides.
8. `/seam-craft` — Prevent white flash at scene boundaries. Set opaque `#root` background. Overlap scene wrappers. Hold final frames at cuts.
9. `/hyperframes-registry` — Before hand-building any visual, search the registry: `npx hyperframes add <block>`. 450+ blocks available (transitions, overlays, titles, charts, lower-thirds).
10. `/style-library` — Use consistent motion-graphics cards across scenes. Pick a style pack and stick to it.
11. `/sound-effects` — Generate contextual SFX via ElevenLabs for transitions (whoosh, pop, tick). Don't reuse the same SFX on every transition.
12. `/music` or `/acestep` — Generate a background track that matches the reel's energy. 120-130 BPM for fast reels, 80-90 BPM for calm explainers.

### Tier 3 — Premium (pick based on video type)

Load Tier 2 plus 2-5 skills from the matching category:

#### Talking-Head Reel (raw footage → polished reel)
- `/ghost-editor` — 21 named styles (Clean OS, Seoul list, RESULT, etc.). Full pipeline: prep → transcribe → takes → beats → build → approve → QA → deliver.
- `/short-form-edit` — Curiosity-led openings, earned payoffs, story-driven cuts, transcript-synced motion graphics.
- `/facecammaxxing` — 22 effects: text-behind, glass-graph, kinetic-caption, lean-in, spotlight, freeze-frame. Requires face tracking via `track.py`.
- `/cut-silences` — Remove pauses from raw footage (Agent 1).
- `/cut-mistakes` — Remove stutters, repeats, false starts (Agent 2, review-gated).

#### Educational Explainer
- `/anything2explainer` — 8-phase pipeline: research → narration → storyboard → components → parallel build → render → QC. Code-drawn, 100% original.
- `/animation-styles` — 39 styles: whiteboard, chalkboard, watercolor, pixel art, hologram HUD, etc.
- `/manim-composer` — Plan scene-by-scene for math/science videos.
- `/manimce-best-practices` — Implement with Manim Community Edition.
- `/d3-viz` — Data visualizations with D3.js.

#### Product / App Demo
- `/website-to-hyperframes` — Capture a URL and turn it into a video.
- `/oversized-cursor` — Brand-motif cursor, off-screen entry, tip-targeting, click-ignites-beat.
- `/playwright-recording` — Record browser interactions as video.
- `/threejs-fundamentals` + `/threejs-materials` — 3D product shots.

#### Brand Showreel
- `/motion-showreel` — 10-30s showreel: one brand motif transformed through craft chapters, persistent HUD, BPM-locked cuts.
- `/visual-style` — Create/extract a portable design system.
- `/changelog-video` — Weekly changelog → branded video.

#### AI-Generated B-Roll
- `/ltx2` — LTX-2.3 text-to-video and image-to-video clips.
- `/ai-video-gen` — Multi-provider gateway (VEO, Kling, Sora, Runway, Seedance, MiniMax).
- `/flux-best-practices` — FLUX image generation for stills/backgrounds.
- `/bfl-api` — BFL FLUX API integration.

#### Long-Form → Shorts
- `/claude-shorts` — 10-step pipeline: transcribe → score 8-12 candidates → snap boundaries → render with captions → platform export.
- `/video-storytelling` — Design persistent visual world (not sequence of graphics).
- `/edit-video` — Full talking-head edit pipeline.

#### Avatar / Presenter
- `/avatar-video` — HeyGen avatar with scene control.
- `/create-video` — HeyGen prompt→video.
- `/text-to-speech` — HeyGen Starfish TTS.
- `/elevenlabs` — Premium voice, SFX, music.
- `/video-translate` — Translate/dub into other languages.

## Project Structure

Each reel is a HyperFrames project in `projects/`:
```
projects/<slug>-<timestamp>/
├── index.html          ← main composition (GSAP timeline)
├── package.json        ← npm run dev/check/render/share
├── hyperframes.json    ← HyperFrames config
├── meta.json           ← project metadata
├── reel_data.json      ← REEL_DATA for template injection
├── timestamps.json     ← Whisper word timestamps
├── assets/
│   ├── voiceover.wav   ← generated voice
│   └── brand/          ← dp.jpg, voice refs, bgm, sfx
├── render.mp4          ← raw render
└── final.mp4           ← composed with audio
```

## Verification Gates

Before marking any video as done:
1. `npx hyperframes check` — zero errors
2. `npx hyperframes snapshot --at 0,2,5,10,15,20,25,30` — visually inspect key frames
3. Verify captions are synced to voiceover (not early/late)
4. Verify loudness: `ffprobe` shows -14 LUFS ± 1
5. Verify no white flash at scene transitions
6. Verify end-card shows @zerolatency.ai with Follow button

## Commands

```bash
# Studio GUI
double-click Claude_Influence.command

# Pipeline
python scripts/pipeline.py --topic "Topic" --duration 30 --style light

# Individual steps
python scripts/voice_gen.py --engine edge --script "text"
python scripts/timestamps.py voice.wav --output timestamps.json
python scripts/render.py --project projects/my-reel
python scripts/compose.py --video render.mp4 --voice voice.wav

# HyperFrames (from project dir)
npm run dev          # preview
npm run check        # lint
npm run render       # MP4
npm run share        # review link
npx hyperframes snapshot --at 1,5,10,20,25
```
