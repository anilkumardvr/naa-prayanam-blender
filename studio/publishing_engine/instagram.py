"""Instagram Reels through Meta's Content Publishing API (resumable upload, no public file URL needed)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode

from ..net import request
from .guard import Blocked, confirm_account


def _api(tok, p):
    """A key from a Meta app's Instagram login ("IG...") works on graph.instagram.com, a system user's key ("EAA...") on graph.facebook.com."""
    own = not tok.startswith("EAA")
    return f"https://graph.{'instagram' if own else 'facebook'}.com/{p['graph_version']}", own


def _account(tok, p, cfg, **kw):
    """Asks Instagram whose key this is; stops unless it is exactly the account in config/publishing.yaml."""
    G, own = _api(tok, p)
    _, _, d = request("GET", f"{G}/me?fields=user_id,username" if own else f"{G}/{p['account_id']}?fields=id,username", {"Authorization": f"Bearer {tok}"}, where="Instagram account check", **kw)
    d = json.loads(d)
    confirm_account(str(d.get("user_id") if own else d.get("id")), p["account_id"], cfg)
    return d.get("username", "")


def check(p, cfg, tok=None, refresh=False, **kw):
    """Does the key open the right account? Posts nothing. refresh: an "IG..." key lives 60 days, and this starts them again."""
    tok = tok or os.environ.get("IG_ACCESS_TOKEN")
    if not tok:
        raise Blocked("the secret IG_ACCESS_TOKEN is not set (docs/credentials.md)")
    name = _account(tok, p, cfg, **kw)
    if refresh and _api(tok, p)[1]:
        _, _, d = request("GET", "https://graph.instagram.com/refresh_access_token?" + urlencode({"grant_type": "ig_refresh_token", "access_token": tok}), {}, where="Instagram key renewal", **kw)
        if json.loads(d).get("access_token") != tok:
            raise Blocked("Instagram gave a different key instead of renewing this one: make a new one and replace the secret IG_ACCESS_TOKEN within 60 days")
    return name


def publish(video, thumb, meta, p, cfg, ledger, episode, sha, tok=None, sleep=time.sleep, **kw):
    state, rec = ledger.begin("instagram", episode, sha)
    if state == "done":
        return rec
    uid = p["account_id"]
    try:
        tok = tok or os.environ.get("IG_ACCESS_TOKEN")
        if not tok:
            raise Blocked("Instagram credentials are not configured (docs/credentials.md)")
        H = {"Authorization": f"Bearer {tok}"}
        G, own = _api(tok, p)
        _account(tok, p, cfg, sleep=sleep, **kw)
        link = os.environ.get("NP_VIDEO_URL")  # the way that the owner's other channels already post; without it the file is uploaded
        if own and state == "new" and not link:
            raise Blocked("NP_VIDEO_URL is missing: with this kind of key Instagram fetches the video from a link")
        if state == "new":
            _, _, d = request("POST", f"{G}/{uid}/media", H, {"media_type": "REELS", **({"video_url": link} if link else {"upload_type": "resumable"}), "caption": meta.get("caption", ""), "share_to_feed": True, **({"cover_url": meta["cover_url"]} if meta.get("cover_url") else {"thumb_offset": meta.get("thumb_offset_ms", 0)})}, where="Instagram container", sleep=sleep, **kw)
            cid = json.loads(d)["id"]
            if not link:
                data = Path(video).read_bytes()
                request("POST", f"https://rupload.facebook.com/ig-api-upload/{p['graph_version']}/{cid}", {"Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(data))}, data, where="Instagram upload", sleep=sleep, **kw)
            rec = {"resume": cid}
            ledger.update("instagram", episode, state="uploaded", resume=cid)  # containers are invisible until published
    except Exception:
        if state == "new" and "resume" not in rec:
            ledger.update("instagram", episode, state="failed_before_upload")
        raise
    cid = rec["resume"]
    for _ in range(60):
        _, _, d = request("GET", f"{G}/{cid}?fields=status_code", H, where="Instagram processing", sleep=sleep, **kw)
        s = json.loads(d)["status_code"]
        if s in ("FINISHED", "PUBLISHED"):
            break
        if s in ("ERROR", "EXPIRED"):
            ledger.update("instagram", episode, state="failed_before_upload", resume=None)
            raise Blocked(f"Instagram could not process the video ({s}); it was not published and can be tried again")
        sleep(10)
    else:
        raise Blocked("Instagram is still processing; run this again later")
    mid = None
    if s == "FINISHED":  # a container publishes once; PUBLISHED means an earlier attempt already succeeded
        _, _, d = request("POST", f"{G}/{uid}/media_publish", H, {"creation_id": cid}, where="Instagram publish", retry_unsafe=False, sleep=sleep, **kw)
        mid = json.loads(d)["id"]
    ledger.update("instagram", episode, state="published", id=mid, resume=None)
    return ledger.d[f"instagram:{episode}"]
