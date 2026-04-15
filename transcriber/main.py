"""Entry point for the YouTube playlist transcriber agent.

Reads config from the environment, lists every video in the configured
playlist, fetches captions for any video we haven't processed yet, and
uploads each transcript as a standalone ``.txt`` file to a Google Drive
folder. The set of already-processed video IDs is persisted in
``data/processed_videos.json``, which the GitHub Actions workflow
commits back to the repo after each run.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

from transcriber.config import Config
from transcriber.drive import DriveClient
from transcriber.youtube import (
    PERMANENT_TRANSCRIPT_ERRORS,
    fetch_transcript,
    list_playlist_videos,
)

LOG = logging.getLogger("transcriber")

STATE_PATH = Path("data/processed_videos.json")

# Characters that are illegal or awkward in Drive / filesystem filenames.
_BAD_FILENAME_CHARS = '<>:"/\\|?*\n\r\t'


def load_state() -> dict[str, Any]:
    if not STATE_PATH.exists():
        return {"processed": []}
    return json.loads(STATE_PATH.read_text())


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n")


def safe_filename(video: dict[str, Any]) -> str:
    title = video.get("title") or video["video_id"]
    cleaned = "".join("_" if c in _BAD_FILENAME_CHARS else c for c in title).strip()
    cleaned = cleaned[:150].rstrip(". ") or video["video_id"]
    return f"{cleaned} [{video['video_id']}].txt"


def _segment_text(segment: Any) -> str:
    if isinstance(segment, dict):
        return segment.get("text", "") or ""
    return getattr(segment, "text", "") or ""


def format_transcript(video: dict[str, Any], segments: list[Any]) -> str:
    header = (
        f"Title: {video.get('title', '')}\n"
        f"Video ID: {video['video_id']}\n"
        f"URL: https://www.youtube.com/watch?v={video['video_id']}\n"
        f"Channel: {video.get('channel_title', '')}\n"
        f"Published: {video.get('published_at', '')}\n"
        + "-" * 60
        + "\n\n"
    )
    body = "\n".join(t for t in (_segment_text(s) for s in segments) if t)
    return header + body + "\n"


def main() -> int:
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    config = Config.from_env()
    state = load_state()
    processed: set[str] = set(state.get("processed", []))

    LOG.info("Polling playlist %s", config.playlist_id)
    videos = list_playlist_videos(config.youtube_api_key, config.playlist_id)
    LOG.info(
        "Playlist contains %d videos (%d already processed)",
        len(videos),
        len(processed),
    )

    new_videos = [v for v in videos if v["video_id"] not in processed]
    if not new_videos:
        LOG.info("No new videos to transcribe.")
        return 0

    drive = DriveClient(
        credentials_json=config.oauth_credentials_json,
        token_json=config.oauth_token_json,
        folder_id=config.drive_folder_id,
    )

    uploaded = 0
    skipped = 0
    deferred = 0
    for video in new_videos:
        vid = video["video_id"]
        LOG.info("Processing %s — %s", vid, video.get("title", ""))
        try:
            segments = fetch_transcript(vid)
        except PERMANENT_TRANSCRIPT_ERRORS as exc:
            LOG.warning("No transcript available for %s: %s", vid, exc)
            processed.add(vid)
            skipped += 1
            continue
        except Exception as exc:  # transient — don't mark processed, retry next run
            LOG.error("Transient error fetching %s: %s", vid, exc)
            deferred += 1
            continue

        try:
            drive.upload_text(
                filename=safe_filename(video),
                content=format_transcript(video, segments),
            )
        except Exception as exc:
            LOG.error("Failed uploading %s to Drive: %s", vid, exc)
            deferred += 1
            continue

        processed.add(vid)
        uploaded += 1

    state["processed"] = sorted(processed)
    save_state(state)
    LOG.info(
        "Run complete. uploaded=%d skipped_no_transcript=%d deferred=%d",
        uploaded,
        skipped,
        deferred,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
