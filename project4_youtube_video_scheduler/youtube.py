"""
YouTube integration: Google OAuth 2.0 connection, encrypted token storage and
video upload through the YouTube Data API v3.
"""

import json
import os

from cryptography.fernet import Fernet
from flask import current_app
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from config import encryption_key


class YouTubeError(Exception):
    def __init__(self, message, retryable=False):
        super().__init__(message)
        self.retryable = retryable


def client_config():
    cfg = current_app.config
    if cfg.get("GOOGLE_CLIENT_ID") and cfg.get("GOOGLE_CLIENT_SECRET"):
        return {"web": {
            "client_id": cfg["GOOGLE_CLIENT_ID"],
            "client_secret": cfg["GOOGLE_CLIENT_SECRET"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [cfg["OAUTH_REDIRECT_URI"]],
        }}
    if os.path.exists(cfg["GOOGLE_CLIENT_SECRETS_FILE"]):
        with open(cfg["GOOGLE_CLIENT_SECRETS_FILE"], encoding="utf-8") as f:
            return json.load(f)
    return None


def client_configured():
    return client_config() is not None


def _fernet():
    return Fernet(encryption_key(current_app.config))


def encrypt_credentials(credentials):
    return _fernet().encrypt(credentials.to_json().encode()).decode()


def decrypt_credentials(token):
    info = json.loads(_fernet().decrypt(token.encode()).decode())
    return Credentials.from_authorized_user_info(info, current_app.config["YOUTUBE_SCOPES"])


def _allow_local_http():
    uri = current_app.config["OAUTH_REDIRECT_URI"]
    if uri.startswith("http://localhost") or uri.startswith("http://127.0.0.1"):
        os.environ["OAUTHLIB_INSECURE_TRANSPORT"] = "1"


def build_flow(state=None):
    _allow_local_http()
    flow = Flow.from_client_config(client_config(), scopes=current_app.config["YOUTUBE_SCOPES"], state=state)
    flow.redirect_uri = current_app.config["OAUTH_REDIRECT_URI"]
    return flow


def authorization_url():
    flow = build_flow()
    url, state = flow.authorization_url(access_type="offline", include_granted_scopes="true", prompt="consent")
    return url, state, getattr(flow, "code_verifier", None)


def exchange_code(state, authorization_response, code_verifier=None):
    flow = build_flow(state)
    if code_verifier:
        flow.code_verifier = code_verifier
    flow.fetch_token(authorization_response=authorization_response)
    return flow.credentials


def fresh_credentials(account):
    credentials = decrypt_credentials(account.encrypted_credentials)
    if not credentials.valid:
        if not credentials.refresh_token:
            raise YouTubeError("YouTube access has expired. Reconnect the channel.")
        try:
            credentials.refresh(Request())
        except Exception as exc:
            raise YouTubeError(f"Could not refresh YouTube access: {exc}. Reconnect the channel.") from exc
        account.encrypted_credentials = encrypt_credentials(credentials)
    return credentials


def channel_info(credentials):
    service = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    items = service.channels().list(part="snippet", mine=True).execute().get("items", [])
    if not items:
        raise YouTubeError("This Google account has no YouTube channel. Create a channel first, then connect again.")
    snippet = items[0]["snippet"]
    return {
        "channel_id": items[0]["id"],
        "channel_title": snippet.get("title"),
        "channel_thumbnail": snippet.get("thumbnails", {}).get("default", {}).get("url"),
    }


def revoke(account):
    import requests
    try:
        credentials = decrypt_credentials(account.encrypted_credentials)
        token = credentials.refresh_token or credentials.token
        requests.post("https://oauth2.googleapis.com/revoke", params={"token": token}, timeout=10)
    except Exception:
        pass


def _http_error_message(exc):
    try:
        detail = json.loads(exc.content.decode())["error"]
        reason = detail.get("errors", [{}])[0].get("reason", "")
        return f"{detail.get('message', str(exc))} ({reason})" if reason else detail.get("message", str(exc))
    except Exception:
        return str(exc)


RETRYABLE_STATUS = {500, 502, 503, 504}


def upload_video(credentials, video_path, metadata, thumbnail_path=None, progress=None):
    service = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    body = {
        "snippet": {
            "title": metadata["title"][:100],
            "description": (metadata.get("description") or "")[:5000],
            "tags": metadata.get("tags") or [],
            "categoryId": metadata.get("category_id") or "26",
        },
        "status": {
            "privacyStatus": metadata.get("visibility", "private"),
            "selfDeclaredMadeForKids": bool(metadata.get("made_for_kids")),
        },
    }
    media = MediaFileUpload(video_path, chunksize=8 * 1024 * 1024, resumable=True,
                            mimetype=metadata.get("content_type") or "video/*")
    request = service.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    try:
        while response is None:
            status, response = request.next_chunk(num_retries=3)
            if status and progress:
                progress(int(status.progress() * 100))
    except HttpError as exc:
        raise YouTubeError(_http_error_message(exc), retryable=exc.resp.status in RETRYABLE_STATUS) from exc
    except (ConnectionError, TimeoutError, OSError) as exc:
        raise YouTubeError(f"Network error during upload: {exc}", retryable=True) from exc

    video_id = response["id"]
    warning = None
    if thumbnail_path:
        try:
            service.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(thumbnail_path)).execute()
        except HttpError as exc:
            warning = f"Video published, but the thumbnail was rejected: {_http_error_message(exc)}"
    return {
        "video_id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "privacy": response.get("status", {}).get("privacyStatus"),
        "warning": warning,
    }
