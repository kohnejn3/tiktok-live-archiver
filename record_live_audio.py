# Requires:
#   pip install playwright
#   python -m playwright install chromium
#
# Usage:
#   python record_live_audio.py [seconds] [live_url]
#   - defaults to headful (window visible). Set HEADLESS=1 to run headless.
#   - prompts for creator username if live_url not provided.
# Records audio from a TikTok LIVE page into captures/tiktok_audio_YYYYMMDD_HHMMSS.webm

import asyncio
import base64
import datetime
import os
import pathlib
import sys
from typing import List

from playwright.async_api import async_playwright, TimeoutError

# Optional default username; leave blank to always prompt
DEFAULT_USERNAME = ""
PROFILE_DIR = pathlib.Path("browser_profile")


async def record_audio(record_seconds: int, live_url: str) -> pathlib.Path:
    """Open the live page, tap play, capture audio stream, and save as webm."""
    out_dir = pathlib.Path("captures")
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out_file = out_dir / f"tiktok_audio_{ts}.webm"
    PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    chunks: List[bytes] = []
    # Default to headful; set HEADLESS=1 to run headless
    headless = bool(os.environ.get("HEADLESS"))

    async with async_playwright() as p:
        launch_args = ["--autoplay-policy=no-user-gesture-required"]
        if headless:
            launch_args.insert(0, "--headless=new")

        context = await p.chromium.launch_persistent_context(
            user_data_dir=str(PROFILE_DIR),
            headless=headless,
            args=launch_args,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 720},
            locale="en-US",
            extra_http_headers={
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.tiktok.com/",
            },
        )
        page = await context.new_page()

        await page.expose_binding(
            "saveChunk",
            lambda _source, b64: chunks.append(base64.b64decode(b64)),
        )

        try:
            await page.goto(live_url, wait_until="domcontentloaded", timeout=60_000)

            # Handle consent/overlays quickly
            for sel in [
                "button:has-text('Accept')",
                "button:has-text('I agree')",
                "button:has-text('Allow all')",
                "text=Accept all",
                "button:has-text('Continue')",
                "button:has-text('Watch LIVE')",
            ]:
                try:
                    await page.click(sel, timeout=2_000)
                except Exception:
                    continue

            # Try to trigger play and wait for <video>
            try:
                await page.click("video", timeout=5_000)
            except Exception:
                try:
                    await page.click("body", timeout=5_000)
                except Exception:
                    pass

            await page.wait_for_timeout(500)
            video_locator = page.locator("video").first
            await video_locator.wait_for(timeout=90_000, state="attached")

            # Wire up MediaRecorder in the page to send base64 chunks back
            await page.evaluate(
                """
                () => {
                    const video = document.querySelector("video");
                    if (!video) throw new Error("No <video> element found.");

                    const stream = video.captureStream();
                    const audioTracks = stream.getAudioTracks();
                    if (!audioTracks.length) throw new Error("No audio track in stream.");

                    const audioStream = new MediaStream(audioTracks);
                    const rec = new MediaRecorder(audioStream, { mimeType: "audio/webm;codecs=opus" });

                    window.__recorder = rec;
                    rec.ondataavailable = async (e) => {
                        if (e.data && e.data.size) {
                            const buf = await e.data.arrayBuffer();
                            const b64 = btoa(String.fromCharCode(...new Uint8Array(buf)));
                            await window.saveChunk(b64);
                        }
                    };
                    rec.start(1000);

                    // Ensure playback is running
                    video.muted = false;
                    video.play().catch(() => {});
                }
                """
            )

            await page.wait_for_timeout(record_seconds * 1000)
            await page.evaluate("window.__recorder && window.__recorder.stop();")
            await page.wait_for_timeout(1500)  # allow final chunk
        except TimeoutError as e:
            # Grab a screenshot for debugging overlay/consent issues
            try:
                snap_path = out_dir / f"record_error_{ts}.png"
                await page.screenshot(path=snap_path, full_page=True)
                print(f"Saved error screenshot to {snap_path}")
            except Exception:
                pass
            await context.close()
            raise RuntimeError(f"Timed out waiting for video/audio: {e}")
        finally:
            await context.close()

    if not chunks:
        raise RuntimeError("No audio chunks were captured.")

    out_file.write_bytes(b"".join(chunks))
    return out_file


def main():
    seconds = int(sys.argv[1]) if len(sys.argv) > 1 else 300

    if len(sys.argv) > 2:
        live_url = sys.argv[2]
    else:
        username = DEFAULT_USERNAME
        if not username:
            username = input("Enter creator username (without @): ").strip()
        if not username:
            print("No username provided. Exiting.")
            sys.exit(1)
        live_url = f"https://www.tiktok.com/@{username}/live"

    print(f"Recording {seconds} seconds from {live_url} ...")
    out_path = asyncio.run(record_audio(seconds, live_url))
    size_kb = out_path.stat().st_size // 1024
    print(f"Saved {size_kb} KB to {out_path}")


if __name__ == "__main__":
    main()
