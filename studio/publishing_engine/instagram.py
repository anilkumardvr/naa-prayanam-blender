"""Instagram Reels through Meta's Content Publishing API (resumable upload, no public file URL needed)."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from ..net import request
from .guard import Blocked, confirm_account


def check(p, cfg, tok=None, **kw):
    """Does the key open the right account? Posts nothing."""
    tok = tok or os.environ.get("IG_ACCESS_TOKEN")
    if not tok:
        raise Blocked("the secret IG_ACCESS_TOKEN is not set (docs/credentials.md)")
    _, _, d = request("GET", f"https://graph.facebook.com/{p['graph_version']}/{p['account_id']}?fields=id,username", {"Authorization": f"Bearer {tok}"}, where="Instagram account check", **kw)
    d = json.loads(d)
    confirm_account(d.get("id"), p["account_id"], cfg)
    return d.get("username", "")


def publish(video, thumb, meta, p, cfg, ledger, episode, sha, tok=None, sleep=time.sleep, **kw):
    state, rec = ledger.begin("instagram", episode, sha)
    if state == "done":
        return rec
    G, uid = f"https://graph.facebook.com/{p['graph_version']}", p["account_id"]
    try:
        tok = tok or os.environ.get("IG_ACCESS_TOKEN")
        if not tok:
            raise Blocked("Instagram credentials are not configured (docs/credentials.md)")
        H = {"Authorization": f"Bearer {tok}"}
        _, _, d = request("GET", f"{G}/{uid}?fields=id,username", H, where="Instagram account check", sleep=sleep, **kw)
        confirm_account(json.loads(d).get("id"), uid, cfg)
        if state == "new":
            _, _, d = request("POST", f"{G}/{uid}/media", H, {"media_type": "REELS", "upload_type": "resumable", "caption": meta.get("caption", ""), "share_to_feed": True, **({"cover_url": meta["cover_url"]} if meta.get("cover_url") else {"thumb_offset": meta.get("thumb_offset_ms", 0)})}, where="Instagram container", sleep=sleep, **kw)
            cid = json.loads(d)["id"]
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
