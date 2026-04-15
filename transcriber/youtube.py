"""YouTube playlist listing and transcript fetching."""

from __future__ import annotations

from typing import Any

from googleapiclient.discovery import build
from youtube_transcript_api import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
)

# Errors that mean "this video will never have a transcript" — safe to mark
# processed and move on. Anything else should bubble up so we retry next run.
PERMANENT_TRANSCRIPT_ERRORS: tuple[type[Exception], ...] = (
    TranscriptsDisabled,
    NoTranscriptFound,
    VideoUnavailable,
)


def list_playlist_videos(api_key: str, playlist_id: str) -> list[dict[str, Any]]:
    """Return every video in the given playlist, paginating through all pages.

    Each entry contains ``video_id``, ``title``, ``channel_title`` and
    ``published_at`` — everything we need to build a transcript header.
    """
    youtube = build("youtube", "v3", developerKey=api_key, cache_discovery=False)
    videos: list[dict[str, Any]] = []
    page_token: str | None = None
    while True:
        response = (
            youtube.playlistItems()
            .list(
                part="snippet,contentDetails",
                playlistId=playlist_id,
                maxResults=50,
                pageToken=page_token,
            )
            .execute()
        )
        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            video_id = content.get("videoId") or snippet.get("resourceId", {}).get("videoId")
            if not video_id:
                continue
            videos.append(
                {
                    "video_id": video_id,
                    "title": snippet.get("title", "").strip() or video_id,
                    "channel_title": snippet.get(
                        "videoOwnerChannelTitle", snippet.get("channelTitle", "")
                    ),
                    "published_at": content.get(
                        "videoPublishedAt", snippet.get("publishedAt", "")
                    ),
                }
            )
        page_token = response.get("nextPageToken")
        if not page_token:
            break
    return videos


def fetch_transcript(video_id: str) -> list[dict[str, Any]]:
    """Fetch transcript segments for ``video_id``.

    Prefers a manually-created English transcript, falls back to an
    auto-generated English transcript, and finally to whatever is available.
    Raises one of :data:`PERMANENT_TRANSCRIPT_ERRORS` if no transcript exists.
    """
    transcripts = YouTubeTranscriptApi.list_transcripts(video_id)
    try:
        transcript = transcripts.find_manually_created_transcript(["en"])
    except NoTranscriptFound:
        try:
            transcript = transcripts.find_generated_transcript(["en"])
        except NoTranscriptFound:
            # Last resort: take the first transcript of any language.
            transcript = next(iter(transcripts))
    return transcript.fetch()
