# Requires:
#   pip install openai-whisper
#   ffmpeg installed on PATH
# Optional (music suppression via vocal separation):
#   pip install demucs torch
#   demucs --help  (to download models on first run)
#
# Usage examples:
#   python transcribe_audio.py                     # uses latest file in captures/
#   python transcribe_audio.py captures/foo.webm   # transcribe specific file
#   python transcribe_audio.py --separate          # try to strip music with demucs first
#   python transcribe_audio.py --start "2025-12-11 10:06:10"  # force base start time

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import whisper

CAPTURE_DIR = Path("captures")


def latest_capture() -> Optional[Path]:
    """Return most recent audio file in captures/."""
    if not CAPTURE_DIR.exists():
        return None
    files = sorted(
        (p for p in CAPTURE_DIR.iterdir() if p.is_file()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return files[0] if files else None


def base_start_time(audio_path: Path, override: Optional[str]) -> datetime:
    """Determine the absolute start time for timestamping segments."""
    if override:
        try:
            return datetime.fromisoformat(override)
        except ValueError as e:
            raise RuntimeError(f"Could not parse --start '{override}': {e}")

    # Try to parse from filename, e.g., tiktok_audio_YYYYMMDD_HHMMSS.webm
    m = re.search(r"(\d{8}_\d{6})", audio_path.name)
    if m:
        try:
            return datetime.strptime(m.group(1), "%Y%m%d_%H%M%S")
        except ValueError:
            pass

    # Fallback: file modification time
    return datetime.fromtimestamp(audio_path.stat().st_mtime)


def separate_vocals(input_path: Path) -> Path:
    """Run demucs vocal separation to reduce music. Returns path to vocals track."""
    if not shutil.which("demucs"):
        raise RuntimeError("demucs not found on PATH. Install with: pip install demucs torch")

    with tempfile.TemporaryDirectory() as tmpdir:
        tmpdir_path = Path(tmpdir)
        # demucs outputs to ./separated/<model>/<basename>/vocals.wav
        cmd = [
            "demucs",
            "--two-stems",
            "vocals",
            "--mp3",
            "--out",
            str(tmpdir_path),
            str(input_path),
        ]
        subprocess.run(cmd, check=True)
        # Locate vocals file
        separated_root = next(tmpdir_path.joinpath("separated").iterdir())
        song_dir = next(separated_root.iterdir())
        vocals = song_dir / "vocals.mp3"
        if not vocals.exists():
            vocals = song_dir / "vocals.wav"
        if not vocals.exists():
            raise RuntimeError("demucs finished but vocals file not found.")

        final_path = input_path.with_name(input_path.stem + "_vocals" + vocals.suffix)
        shutil.copyfile(vocals, final_path)
        return final_path


def transcribe_file(
    audio_path: Path, model_size: str, language: Optional[str], start_override: Optional[str]
) -> Path:
    """Transcribe audio file with Whisper and write a .txt next to it."""
    model = whisper.load_model(model_size)
    result = model.transcribe(str(audio_path), language=language)
    base_dt = base_start_time(audio_path, start_override)

    transcript_path = audio_path.with_suffix(".txt")
    with transcript_path.open("w", encoding="utf-8") as f:
        f.write(result["text"].strip())
        f.write("\n\n")
        f.write(f"Base start: {base_dt.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write("---- Segments ----\n")
        for seg in result["segments"]:
            start = float(seg["start"])
            end = float(seg["end"])
            text = seg["text"].strip()
            abs_start = (base_dt + timedelta(seconds=start)).strftime("%Y-%m-%d %H:%M:%S")
            abs_end = (base_dt + timedelta(seconds=end)).strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"[{abs_start} - {abs_end}] {text}\n")

    return transcript_path


def main():
    parser = argparse.ArgumentParser(description="Transcribe TikTok live audio capture.")
    parser.add_argument("audio_file", nargs="?", help="Path to audio file (defaults to latest in captures/)")
    parser.add_argument("--model", default="small", help="Whisper model size (tiny/base/small/medium/large)")
    parser.add_argument("--language", default=None, help="Force language code (e.g., en)")
    parser.add_argument("--separate", action="store_true", help="Use demucs to isolate vocals before transcribing")
    parser.add_argument(
        "--start",
        help="Override base start datetime for timestamps (e.g., '2025-12-11 10:06:10'). "
        "Defaults to timestamp from filename or file mtime.",
    )
    args = parser.parse_args()

    audio_path: Optional[Path]
    if args.audio_file:
        audio_path = Path(args.audio_file)
    else:
        audio_path = latest_capture()

    if not audio_path or not audio_path.exists():
        print("No audio file found. Provide a path or record first (captures/*.webm).", file=sys.stderr)
        sys.exit(1)

    print(f"Using audio: {audio_path}")

    if args.separate:
        print("Separating vocals with demucs to reduce music...")
        try:
            audio_path = separate_vocals(audio_path)
            print(f"Using vocals-only file: {audio_path}")
        except Exception as e:
            print(f"demucs failed or unavailable ({e}); continuing with original audio.")

    print(f"Transcribing with Whisper ({args.model})...")
    transcript_path = transcribe_file(audio_path, args.model, args.language, args.start)
    print(f"Transcript saved to {transcript_path}")


if __name__ == "__main__":
    main()
