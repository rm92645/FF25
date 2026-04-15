"""Google Drive client for uploading transcript files."""

from __future__ import annotations

import io
import json
import logging
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

LOG = logging.getLogger(__name__)

# drive.file is the narrowest scope that lets us create files. The agent can
# only see/modify files it creates, which is exactly what we want.
SCOPES = ["https://www.googleapis.com/auth/drive.file"]


class DriveClient:
    def __init__(self, credentials_json: str, token_json: str, folder_id: str) -> None:
        client_info = json.loads(credentials_json)
        installed = client_info.get("installed") or client_info.get("web") or client_info
        token_info = json.loads(token_json)

        creds = Credentials(
            token=token_info.get("token"),
            refresh_token=token_info.get("refresh_token"),
            token_uri=installed.get("token_uri", "https://oauth2.googleapis.com/token"),
            client_id=installed.get("client_id"),
            client_secret=installed.get("client_secret"),
            scopes=SCOPES,
        )
        if not creds.valid:
            creds.refresh(Request())

        self._service = build("drive", "v3", credentials=creds, cache_discovery=False)
        self._folder_id = folder_id

    def upload_text(self, filename: str, content: str) -> str:
        """Upload ``content`` as a plain-text file named ``filename``.

        Returns the new file's Drive ID.
        """
        body: dict[str, Any] = {
            "name": filename,
            "parents": [self._folder_id],
            "mimeType": "text/plain",
        }
        media = MediaIoBaseUpload(
            io.BytesIO(content.encode("utf-8")),
            mimetype="text/plain",
            resumable=False,
        )
        created = (
            self._service.files()
            .create(body=body, media_body=media, fields="id,name")
            .execute()
        )
        LOG.info("Uploaded %r to Drive as %s", created.get("name"), created.get("id"))
        return created["id"]
