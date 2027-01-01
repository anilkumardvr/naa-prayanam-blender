"""YouTube Data API v3 resumable upload."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode

from ..net import request
from .guard import Blocked, chosen_time, confirm_account, next_slot

UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"


def token(**kw):
    e = {k: os.environ.get(f"YT_{k.upper()}") for k in ("client_id", "client_secret", "refresh_token")}
    if os.environ.get("YOUTUBE_SIGNIN"):  # one secret, made by scripts/connect_youtube.py
        e = {k: json.loads(os.environ["YOUTUBE_SIGNIN"]).get(k) for k in e}
    if not all(e.values()):
        raise Blocked("YouTube credentials are not configured (docs/credentials.md)")
    _, _, d = request("POST", "https://oauth2.googleapis.com/token", {"Content-Type": "application/x-www-form-urlencoded"}, urlencode(e | {"grant_type": "refresh_token"}).encode(), where="Google sign-in", **kw)
    return json.loads(d)["access_token"]


def publish(video, thumb, meta, p, cfg, ledger, episode, sha, tok=None, **kw):
    state, rec = ledger.begin("youtube", episode, sha)
    if state == "done":
        return rec
    try:
        tok = tok or token(**kw)
        H = {"Authorization": f"Bearer {tok}"}
        _, _, d = request("GET", "https://www.googleapis.com/youtube/v3/channels?part=id&mine=true", H, where="YouTube channel check", **kw)
        items = json.loads(d).get("items", [])
        confirm_account(items[0]["id"] if len(items) == 1 else None, p["account_id"], cfg)
        size = Path(video).stat().st_size
        if state == "new":
            body = {"snippet": {"title": meta["title"], "description": meta.get("description", ""), "tags": meta.get("tags", []), "categoryId": p["category_id"], "defaultLanguage": "te", "defaultAudioLanguage": "te"},
                    "status": {"privacyStatus": p["privacy"], "selfDeclaredMadeForKids": meta["made_for_kids"], "containsSyntheticMedia": meta["altered_or_synthetic"]}}
            at = chosen_time(meta, p) or next_slot(p, ledger)
            if at:  # YouTube keeps it private and makes it public by itself at this time
                body["status"] |= {"privacyStatus": "private", "publishAt": at}
            _, h, _ = request("POST", UPLOAD, H | {"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)}, body, where="YouTube upload start", **kw)
            rec = {"resume": h["location"]}
            ledger.update("youtube", episode, state="uploading", resume=h["location"], publish_at=at)
    except Exception:
        if state == "new" and "resume" not in rec:
            ledger.update("youtube", episode, state="failed_before_upload")
        raise
    # one upload session = at most one video, however often this is retried
    st, h, d = request("PUT", rec["resume"], H | {"Content-Range": f"bytes */{size}"}, b"", where="YouTube upload status", **kw)
    if st == 308:
        done = int(h["range"].split("-")[1]) + 1 if "range" in h else 0
        with open(video, "rb") as f:
            f.seek(done)
            st, h, d = request("PUT", rec["resume"], H | {"Content-Type": "video/mp4", "Content-Range": f"bytes {done}-{size - 1}/{size}"}, f.read(), where="YouTube upload", retry_unsafe=False, **kw)
    vid = json.loads(d)["id"]
    ledger.update("youtube", episode, state="published", id=vid, url=f"https://youtube.com/shorts/{vid}", resume=None)
    if thumb:
        try:
            _processed(vid, H, **kw)
            request("POST", f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={vid}", H | {"Content-Type": "image/jpeg"}, Path(thumb).read_bytes(), where="YouTube thumbnail", **kw)
        except Exception as e:  # the video is up; a missing custom thumbnail must not trigger a re-upload
            ledger.update("youtube", episode, thumbnail_error=str(e)[:200])
    return ledger.d[f"youtube:{episode}"]


def _processed(vid, H, minutes=20, **kw):
    """Shorts accept a thumbnail only after YouTube has processed the video."""
    sleep = kw.get("sleep", time.sleep)
    for _ in range(minutes * 2):
        _, _, d = request("GET", f"https://www.googleapis.com/youtube/v3/videos?part=processingDetails&id={vid}", H, where="YouTube processing", **kw)
        it = json.loads(d).get("items") or [{}]
        if it[0].get("processingDetails", {}).get("processingStatus") != "processing":
            return
        sleep(30)
