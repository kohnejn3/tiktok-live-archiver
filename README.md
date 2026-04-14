# tiktok-live-archiver

[![Python](https://img.shields.io/badge/python-%3E%3D3.10-3776AB)](https://www.python.org)
[![Playwright](https://img.shields.io/badge/Playwright-chromium-2EAD33)](https://playwright.dev/python/)
[![Whisper](https://img.shields.io/badge/OpenAI-whisper-412991)](https://github.com/openai/whisper)
[![TikTokLive](https://img.shields.io/badge/TikTokLive-signed--ws-ff0050)](https://github.com/isaackogan/TikTokLive)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Three small Python scripts for capturing a TikTok LIVE stream locally: **chat events**, **audio**, and **transcription**. Useful for research, community management, moderation, or just saving a moment from a stream you care about.

## What it demonstrates

- **Async event-stream plumbing** — subscribes to signed WebSocket events from a live room (chat, joins, likes, gifts) using `TikTokLive`
- **Browser automation + stream capture** — Playwright (persistent Chromium context) navigates to the live page, clicks through consent overlays, taps `<video>`, and forwards `MediaRecorder` chunks back to Python as base64 via `expose_binding`
- **Local speech-to-text** — Whisper transcription with optional `demucs` vocal separation for music-heavy streams
- **Three cooperating tools, one pipeline** — each script runs independently or chains together

## Pipeline

```
 ┌────────────────────┐     ┌──────────────────────┐     ┌──────────────────────┐
 │  live_script.py    │     │  record_live_audio.py │     │  transcribe_audio.py │
 │                    │     │                      │     │                      │
 │  Signed WebSocket  │     │  Playwright +         │     │  Whisper (+ optional │
 │  chat stream       │     │  MediaRecorder        │     │  demucs vocal sep)   │
 │                    │     │                      │     │                      │
 │  → prints events   │     │  → captures/*.webm    │     │  → transcript .txt  │
 └────────────────────┘     └──────────────────────┘     └──────────────────────┘
```

## Setup

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

Whisper needs `ffmpeg` on PATH. Optional music-suppression needs `demucs`:

```bash
pip install demucs torch
```

## Usage

### 1. Stream chat events to the console

```bash
python live_script.py <username>
# or
TIKTOK_LIVE_USERNAME=<username> python live_script.py
```

Output:

```
[2026-04-14 17:02:11] [+] Connected to room_id=7...
[2026-04-14 17:02:13] [JOIN] jane_doe (Jane D)
[2026-04-14 17:02:15] [CHAT] jane_doe: hey! (Jane D)
[2026-04-14 17:02:18] [LIKE] jane_doe +15 (total 203)
[2026-04-14 17:02:22] [GIFT] jane_doe sent Rose x3
```

### 2. Record live audio to webm

```bash
python record_live_audio.py 300 https://www.tiktok.com/@<username>/live
```

- First positional arg is duration in seconds (default: 300 / 5 min)
- Second positional arg is the live URL (if omitted, prompts for username)
- Set `HEADLESS=1` to run without a visible browser window
- Reuses a persistent browser profile in `browser_profile/` so consent dialogs only appear once

Output lands in `captures/tiktok_audio_YYYYMMDD_HHMMSS.webm`.

### 3. Transcribe the capture

```bash
python transcribe_audio.py                         # use the most recent file in captures/
python transcribe_audio.py captures/foo.webm       # specific file
python transcribe_audio.py --separate              # strip music with demucs first
python transcribe_audio.py --start "2026-04-14 17:02:00"  # override timestamp base
```

Writes a `.txt` transcript alongside the input. Segments are timestamped using the file's mtime as the base (or `--start` if supplied).

## Responsible use

This tool captures publicly broadcast content for local archival and research. Respect:

- **TikTok's Terms of Service** — don't redistribute captured content without the creator's permission
- **Local law** — some jurisdictions restrict recording of live broadcasts
- **Moderation context** — if you're using the chat stream to moderate, be transparent with participants

## License

MIT — see [LICENSE](./LICENSE).
