"""
Stream TikTok LIVE chat, joins, likes, and gifts to the console with timestamps.

Usage:
    python live_script.py <username>
    TIKTOK_LIVE_USERNAME=someone python live_script.py

Requires:
    pip install TikTokLive
"""

import argparse
import datetime
import os
import sys
import time

from TikTokLive import TikTokLiveClient
from TikTokLive.events import (
    CommentEvent,
    ConnectEvent,
    GiftEvent,
    JoinEvent,
    LikeEvent,
)
from TikTokLive.client.errors import UserOfflineError


def ts() -> str:
    """Formatted timestamp for log lines."""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def resolve_username(args_username: str | None) -> str:
    if args_username:
        return args_username.lstrip("@").strip()
    env_username = os.environ.get("TIKTOK_LIVE_USERNAME", "").lstrip("@").strip()
    if env_username:
        return env_username
    prompt = input("Enter TikTok creator username (without @): ").strip().lstrip("@")
    if not prompt:
        print("No username provided. Exiting.", file=sys.stderr)
        sys.exit(2)
    return prompt


def build_client(unique_id: str) -> TikTokLiveClient:
    client = TikTokLiveClient(unique_id=unique_id)

    @client.on(ConnectEvent)
    async def on_connect(event: ConnectEvent):
        print(f"[{ts()}] [+] Connected to room_id={event.room_id}")

    @client.on(JoinEvent)
    async def on_join(event: JoinEvent):
        u = event.user
        print(f"[{ts()}] [JOIN] {u.unique_id} ({u.nickname})")

    @client.on(CommentEvent)
    async def on_comment(event: CommentEvent):
        u = getattr(event, "user_info", None) or getattr(event, "user", None)
        uid = getattr(u, "unique_id", None) or getattr(u, "username", None) or getattr(u, "nickName", None)
        nickname = (
            getattr(u, "nickname", None)
            or getattr(u, "nick_name", None)
            or getattr(u, "nickName", None)
            or uid
        )
        print(f"[{ts()}] [CHAT] {uid}: {event.comment} ({nickname})")

    @client.on(LikeEvent)
    async def on_like(event: LikeEvent):
        u = event.user
        print(f"[{ts()}] [LIKE] {u.unique_id} +{event.count} (total {event.total})")

    @client.on(GiftEvent)
    async def on_gift(event: GiftEvent):
        u = event.user
        g = event.gift
        print(f"[{ts()}] [GIFT] {u.unique_id} sent {g.name} x{event.repeat_count}")

    return client


def main() -> None:
    parser = argparse.ArgumentParser(description="Stream a TikTok LIVE room's events to the console.")
    parser.add_argument(
        "username",
        nargs="?",
        default=None,
        help="TikTok creator username (without @). Falls back to $TIKTOK_LIVE_USERNAME or an interactive prompt.",
    )
    parser.add_argument(
        "--retry-seconds",
        type=int,
        default=30,
        help="Seconds to wait before retrying when the creator is offline (default: 30).",
    )
    args = parser.parse_args()

    unique_id = resolve_username(args.username)
    print(f"[{ts()}] [INFO] Watching @{unique_id}...")

    client = build_client(unique_id)

    while True:
        try:
            client.run()
            break
        except UserOfflineError as e:
            print(f"[{ts()}] [WARN] Stream offline: {e}. Retrying in {args.retry_seconds}s...")
            time.sleep(args.retry_seconds)
        except KeyboardInterrupt:
            print(f"[{ts()}] [INFO] Stopped by user.")
            break


if __name__ == "__main__":
    main()
