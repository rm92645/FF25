"""One-time OAuth bootstrap for the transcriber agent.

Run this ONCE locally to mint the refresh token the GitHub Actions
workflow needs to write files to your Google Drive.

Prerequisites
-------------
1. Create a Google Cloud project (or reuse one).
2. Enable the "Google Drive API" and "YouTube Data API v3".
3. Under "APIs & Services -> OAuth consent screen" configure an
   External app in Testing mode and add your own Google account as a
   test user. Add the scope:
       https://www.googleapis.com/auth/drive.file
4. Under "APIs & Services -> Credentials" create an
   "OAuth 2.0 Client ID" of type "Desktop app". Download the JSON and
   save it next to this script as ``oauth_client.json``.
5. Install dependencies:  ``pip install -r requirements.txt``

Usage
-----
    python scripts/oauth_setup.py

This opens a browser, prompts for consent, and writes
``oauth_token.json`` into the current directory. Both files contain
secrets — they are gitignored; never commit them.

Afterwards, add these GitHub Actions secrets on the repo:
    YOUTUBE_API_KEY           = API key with YouTube Data API v3 enabled
    YOUTUBE_PLAYLIST_ID       = the playlist ID to monitor
    GDRIVE_FOLDER_ID          = target Drive folder ID (share it with
                                yourself; OAuth writes as your user)
    GOOGLE_OAUTH_CREDENTIALS  = full contents of oauth_client.json
    GOOGLE_OAUTH_TOKEN        = full contents of oauth_token.json
"""

from __future__ import annotations

import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/drive.file"]

CLIENT_PATH = Path("oauth_client.json")
TOKEN_PATH = Path("oauth_token.json")


def main() -> None:
    if not CLIENT_PATH.exists():
        raise SystemExit(
            f"Put your OAuth client JSON at {CLIENT_PATH.resolve()} first. "
            "Download it from Google Cloud Console -> APIs & Services -> "
            "Credentials -> OAuth 2.0 Client IDs (Desktop app)."
        )

    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_PATH), SCOPES)
    # access_type=offline + prompt=consent guarantees we get a refresh_token
    # even if the user has previously authorised this client.
    creds = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
    )

    TOKEN_PATH.write_text(
        json.dumps(
            {
                "token": creds.token,
                "refresh_token": creds.refresh_token,
                "scopes": creds.scopes,
            },
            indent=2,
        )
        + "\n"
    )
    print(f"Wrote {TOKEN_PATH.resolve()}")
    print()
    print("Next: add these as GitHub Actions secrets on the repo —")
    print("  GOOGLE_OAUTH_CREDENTIALS  <- contents of oauth_client.json")
    print("  GOOGLE_OAUTH_TOKEN        <- contents of oauth_token.json")


if __name__ == "__main__":
    main()
