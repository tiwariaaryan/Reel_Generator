# Claude Influence Studio — Complete Skills & Dependencies Reference

All skills, tools, dependencies, scripts, and assets used in this AI-powered reel/video generation project for **@zerolatency.ai**.

---

## Skill Tier System

The project uses a 3-tier skill chain (defined in `skill-chain.json`). Skills load based on the quality level you need.

### Tier 1 — Quick Draft (always loaded, every video)

| Skill | Purpose |
|---|---|
| `/hyperframes` | Build HTML compositions with `data-start`, `data-duration`, GSAP timelines |
| `/gsap` | Motion easing — `power3.out` entrances, `power2.in` exits, `back.out(1.7)` pops |
| `/hyperframes-cli` | Lint, snapshot, and render via CLI (`npx hyperframes check/snapshot/render`) |
| `/captions-overlay` | Lower-third caption overlay (74%-82% height), drop/rail/embed model |
| `/ffmpeg` | Final audio pass — normalize to -14.0 LUFS, mix voice + BGM + SFX |

### Tier 2 — Standard / Publish-Ready (Tier 1 + these 7)

| Skill | Purpose |
|---|---|
| `/motion-doctrine` | Gateway skill — continuous camera feel, exit vector → entry vector between scenes |
| `/cut-the-curve` | Velocity-matched transitions: zoom-through, waterfall cut, rack-focus blur-cut |
| `/seam-craft` | Prevent white flash at scene boundaries, opaque `#root`, overlap wrappers |
| `/hyperframes-registry` | Search 450+ pre-built blocks before hand-building (`npx hyperframes add <block>`) |
| `/style-library` | Consistent motion-graphics cards across scenes |
| `/sound-effects` | Contextual SFX via ElevenLabs (whoosh, pop, tick) |
| `/music` or `/acestep` | Background track generation — 120-130 BPM fast, 80-90 BPM calm |

### Tier 3 — Premium (Tier 2 + pick 2-5 by video type)

#### Talking-Head Reel
| Skill | Purpose |
|---|---|
| `/ghost-editor` | 21 named styles (Clean OS, Seoul list, RESULT, etc.), full 8-step pipeline |
| `/short-form-edit` | Curiosity-led openings, story-driven cuts, transcript-synced motion graphics |
| `/facecammaxxing` | 22 effects: text-behind, glass-graph, kinetic-caption, spotlight, freeze-frame |
| `/cut-silences` | Remove pauses from raw footage |
| `/cut-mistakes` | Remove stutters, repeats, false starts (review-gated) |

#### Educational Explainer
| Skill | Purpose |
|---|---|
| `/anything2explainer` | 8-phase pipeline: research → narration → storyboard → build → render → QC |
| `/animation-styles` | 39 styles: whiteboard, chalkboard, watercolor, pixel art, hologram HUD |
| `/manim-composer` | Scene-by-scene planning for math/science videos |
| `/manimce-best-practices` | Manim Community Edition implementation |
| `/d3-viz` | Data visualizations with D3.js |

#### Product / App Demo
| Skill | Purpose |
|---|---|
| `/website-to-hyperframes` | Capture a URL and turn it into a video |
| `/oversized-cursor` | Brand-motif cursor, off-screen entry, tip-targeting, click-ignites-beat |
| `/playwright-recording` | Record browser interactions as video |
| `/threejs-fundamentals` | 3D product shots — fundamentals |
| `/threejs-materials` | 3D product shots — materials & textures |

#### Brand Showreel
| Skill | Purpose |
|---|---|
| `/motion-showreel` | 10-30s showreel: one brand motif, persistent HUD, BPM-locked cuts |
| `/visual-style` | Create/extract a portable design system |
| `/changelog-video` | Weekly changelog → branded video |

#### AI-Generated B-Roll
| Skill | Purpose |
|---|---|
| `/ltx2` | LTX-2.3 text-to-video and image-to-video clips |
| `/ai-video-gen` | Multi-provider gateway (VEO, Kling, Sora, Runway, Seedance, MiniMax) |
| `/flux-best-practices` | FLUX image generation for stills/backgrounds |
| `/bfl-api` | BFL FLUX API integration |

#### Long-Form → Shorts
| Skill | Purpose |
|---|---|
| `/claude-shorts` | 10-step pipeline: transcribe → score candidates → snap → render → export |
| `/video-storytelling` | Design persistent visual world (not sequence of graphics) |
| `/edit-video` | Full talking-head edit pipeline |

#### Avatar / Presenter
| Skill | Purpose |
|---|---|
| `/avatar-video` | HeyGen avatar with scene control |
| `/create-video` | HeyGen prompt→video |
| `/text-to-speech` | HeyGen Starfish TTS |
| `/elevenlabs` | Premium voice, SFX, music generation |
| `/video-translate` | Translate/dub into other languages |

#### Data Visualization
| Skill | Purpose |
|---|---|
| `/d3-viz` | Charts and data-driven motion graphics |
| `/beautiful-mermaid` | Diagram rendering |
| `/threejs-geometry` | 3D geometry for data viz |
| `/threejs-lighting` | 3D lighting setups |

#### Pure Motion Graphics
| Skill | Purpose |
|---|---|
| `/threejs-shaders` | Custom GLSL shaders |
| `/threejs-postprocessing` | Post-processing effects (bloom, DOF, glitch) |
| `/lottie-bodymovin` | Lottie/Bodymovin animation export |
| `/framer-motion` | React-based motion design |

---

## Installed Skill Repos (in `skills/` folder)

| Folder | Source | Skills Included |
|---|---|---|
| `anthropics-skills` | [github.com/anthropics/skills](https://github.com/anthropics/skills) | frontend-design, theme-factory, slack-gif-creator, canvas-design, brand-guidelines, web-artifacts-builder, algorithmic-art, skill-creator, + 11 more |
| `remotion-skills` | [github.com/remotion-dev/skills](https://github.com/remotion-dev/skills) | remotion-create, remotion-captions, remotion-maps, remotion-render, remotion-elements, remotion-multimedia, remotion-studio, remotion-markup, + 6 more |
| `hyperframes` | [github.com/heygen-com/hyperframes](https://github.com/heygen-com/hyperframes) | HyperFrames core — HTML-to-MP4 rendering engine |
| `facecammaxxing` | [github.com/aaksa/facecammaxxing](https://github.com/aaksa/facecammaxxing) | 22 talking-head effects, background removal (Mac/Linux only) |
| `animation-styles` | [github.com/deenukhan/animation-styles](https://github.com/deenukhan/animation-styles) | 39 drawn visual styles with preview clips |
| `herk-edit-kit` | [github.com/nateherkai/herk-edit-kit](https://github.com/nateherkai/herk-edit-kit) | 406 motion graphics templates + 15 editing skills |
| `ffmpeg-skill` | [github.com/kajisho5/ffmpeg-skill](https://github.com/kajisho5/ffmpeg-skill) | Trim, cut, caption, export for Reels/Shorts |
| `video-use` | [github.com/browser-use/video-use](https://github.com/browser-use/video-use) | Edit video by editing its transcript |
| `video-edit` | [github.com/calesthio/OpenMontage](https://github.com/calesthio/OpenMontage) | Trim, resize, overlay, compress videos |

---

## Bonus Skill Files (in `skills/bonus/`)

Downloaded as `.skill` files — drag into Claude Code to install.

| File | Description | Download Link |
|---|---|---|
| `glass-edit.skill` | Frosted glass panels pop up behind your head showing steps/lists | [Download](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/glass-edit.skill) |
| `split-card-edit.skill` | Split screen — pastel background, progress bars, white card + rounded video window | [Download](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/split-card-edit.skill) |
| `split-journal-edit.skill` | Split layout styled like torn paper with tape, outlined step numbers, red pen circles | [Download](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/split-journal-edit.skill) |
| `ugc-girl-edit.skill` | Soft phone-style edits, two-font captions, handwritten thought window, tilted moodboard | [Download](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/ugc-girl-edit.skill) |
| `AnimateEdit.skill` | Generate 10-second hand-drawn animation from a reference image's style | [Download](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/AnimateEdit.skill) |
| `motion-studio/` | Build 12-second continuous-camera product/app ad with real branding | [Download ZIP](https://valerie-aims-guides.vercel.app/7-claude-skills-for-reels-that-dont-look-ai-made/motion-studio.zip) |

---

## Project Scripts (in `scripts/`)

| Script | Purpose | Usage |
|---|---|---|
| `server.py` | Web UI server for the Studio GUI (port 5555) | `python scripts/server.py` or double-click `Claude_Influence.command` |
| `pipeline.py` | Full end-to-end pipeline: script → voice → timestamps → render → compose | `python scripts/pipeline.py --topic "Topic" --duration 30 --style light` |
| `voice_gen.py` | Voice generation — edge-tts (free) or f5-tts-mlx (voice clone) | `python scripts/voice_gen.py --engine edge --script "text"` |
| `timestamps.py` | Whisper-based word-level timestamp extraction | `python scripts/timestamps.py voice.wav --output timestamps.json` |
| `render.py` | HyperFrames/Puppeteer video rendering | `python scripts/render.py --project projects/my-reel` |
| `compose.py` | Final audio compositing — voice + BGM + SFX mix | `python scripts/compose.py --video render.mp4 --voice voice.wav` |

---

## Templates (in `templates/`)

| Template | Description |
|---|---|
| `kinetic-light.html` | Light editorial UI — warm off-white, coral/emerald accents, card-based layout |
| `kinetic-dark.html` | Dark tech grid — deep background, perspective grid, cyan/emerald accents |
| `endcard.html` | @zerolatency.ai Instagram end-card with DP, handle, and Follow button |

---

## Brand Assets (in `assets/brand/`)

| Asset | Purpose |
|---|---|
| `dp.jpg` | Profile picture for end-card |
| `voice-en.wav` | English voice reference sample |
| `voice-hype.wav` | Energetic voice reference for f5-tts cloning (24kHz, 11.5s) |
| `bgm/tech-beat.wav` | Background music track |
| `sfx/pop.wav` | Pop sound effect for transitions |
| `sfx/tick.wav` | Tick sound effect for checklist items |

---

## Always-On Rules (in `rules/`)

| File | Purpose |
|---|---|
| `brand-identity.md` | Voice generation settings, audio mix levels, end-card spec, Aaryan's tone & speaking style |
| `reel-style.md` | Canvas format (1080x1920, 30fps), color palettes (light/dark), typography, pacing, caption rules, loudness targets |

---

## npm Dependencies (in `package.json`)

| Package | Version | Purpose |
|---|---|---|
| `hyperframes` | ^0.10.49 | HTML-to-MP4 rendering engine |
| `puppeteer` | ^26.3.0 | Fallback browser-based rendering |

---

## Python Dependencies (installed in `venv/`)

| Package | Purpose | Install |
|---|---|---|
| `edge-tts` | Free Microsoft Neural TTS voices | `pip install edge-tts` |
| `openai-whisper` | Local speech transcription with word timestamps | `pip install openai-whisper` |
| `f5-tts-mlx` | Voice cloning on Apple Silicon (Aaryan's voice) | `pip install f5-tts-mlx` |
| `google-generativeai` | AI script generation (optional) | `pip install google-generativeai` |

---

## System Dependencies

| Tool | Version Required | Purpose | Install |
|---|---|---|---|
| Node.js | 22+ | Runtime for HyperFrames and Remotion | [nodejs.org](https://nodejs.org) |
| Git | any | Cloning skill repos | [git-scm.com](https://git-scm.com) |
| git-lfs | any | Large file support for HyperFrames repo | `brew install git-lfs` |
| ffmpeg | any | Video encoding, audio mixing, rendering | `brew install ffmpeg` |
| Python | 3.8+ | Pipeline scripts, server, voice generation | Pre-installed on macOS |

---

## Verification Gates

Before any video is marked as done, it must pass:

1. `npx hyperframes check` — zero errors
2. `npx hyperframes snapshot --at 0,2,5,10,15,20,25,30` — visual frame inspection
3. Caption sync verified against voiceover timestamps
4. Loudness: `ffprobe` confirms -14 LUFS ± 1
5. No white flash at scene transitions
6. End-card shows @zerolatency.ai with Follow button

---

## Quick Start Commands

```bash
# Launch Studio GUI
double-click Claude_Influence.command

# Full pipeline
python scripts/pipeline.py --topic "Your Topic" --duration 30 --style light

# Individual steps
python scripts/voice_gen.py --engine edge --voice en-US-GuyNeural --script "text"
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
