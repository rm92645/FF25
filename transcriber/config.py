"""Environment-backed configuration for the transcriber agent."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    youtube_api_key: str
    playlist_id: str
    oauth_credentials_json: str
    oauth_token_json: str
    drive_folder_id: str

    @classmethod
    def from_env(cls) -> "Config":
        def required(name: str) -> str:
            val = os.environ.get(name)
            if not val:
                raise RuntimeError(f"Missing required environment variable: {name}")
            return val

        return cls(
            youtube_api_key=required("YOUTUBE_API_KEY"),
            playlist_id=required("YOUTUBE_PLAYLIST_ID"),
            oauth_credentials_json=required("GOOGLE_OAUTH_CREDENTIALS"),
            oauth_token_json=required("GOOGLE_OAUTH_TOKEN"),
            drive_folder_id=required("GDRIVE_FOLDER_ID"),
        )
