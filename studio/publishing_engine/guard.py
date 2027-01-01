"""Everything that must be true before a single byte is uploaded."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from ..paths import REPO


INSTAGRAM = "final_instagram.mp4"  # the same episode with the closing line for Instagram


class Blocked(RuntimeError):
    pass


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def config():
    return yaml.safe_load((REPO / "config/publishing.yaml").read_text("utf-8"))


def approve(folder, reviewer, metadata, checklist, qc):
    """Ties approval to this exact video and this exact metadata. Any later change voids it."""
    from ..quality_engine.checks import HUMAN_ITEMS

    folder = Path(folder)
    if not qc.get("ok"):
        raise Blocked("quality report has failures; fix them before approving")
    left = [x for x in HUMAN_ITEMS if x not in checklist]
    if left:
        raise Blocked("human review incomplete: " + "; ".join(left))
    check_metadata(metadata)
    rec = {"reviewer": reviewer, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "video_sha256": sha256(folder / "final.mp4"), "metadata_sha256": _mh(metadata), "checklist": checklist}
    if (folder / INSTAGRAM).exists():
        rec["instagram_sha256"] = sha256(folder / INSTAGRAM)
    (folder / "approval.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False))
    return rec


def _mh(m):
    return hashlib.sha256(json.dumps(m, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def check_metadata(m):
    bad = []
    if not m.get("title") or len(m["title"]) > 100 or re.search(r"[<>]", m["title"]):
        bad.append("title: 1-100 characters, without < or >")
    if len(m.get("description", "").encode()) > 5000 or re.search(r"[<>]", m.get("description", "")):
        bad.append("description: up to 5000 bytes, without < or >")
    if len(m.get("caption", "")) > 2200 or len(re.findall(r"#\w+", m.get("caption", ""))) > 30:
        bad.append("caption: up to 2200 characters and 30 hashtags")
    if not isinstance(m.get("made_for_kids"), bool):
        bad.append("made_for_kids: you must choose true or false")
    if not isinstance(m.get("altered_or_synthetic"), bool):
        bad.append("altered_or_synthetic: you must choose true or false")
    if bad:
        raise Blocked("metadata: " + "; ".join(bad))


def verify(folder, metadata, platform, cfg=None):
    """Returns the platform's settings if, and only if, publishing is allowed."""
    cfg, folder = cfg or config(), Path(folder)
    p = cfg["platforms"][platform]
    if not p["enabled"]:
        raise Blocked(f"{platform} publishing is switched off in config/publishing.yaml")
    if not p.get("account_id"):
        raise Blocked(f"{platform}: the new channel's account_id is not set")
    if p["account_id"] in cfg["never_publish_to"]:
        raise Blocked(f"{platform}: account_id is on the never_publish_to list")
    f = folder / "approval.json"
    if not f.exists():
        raise Blocked("this episode has not been approved")
    a = json.loads(f.read_text())
    if a["video_sha256"] != sha256(folder / "final.mp4"):
        raise Blocked("the video changed after it was approved; review it again")
    if platform == "instagram" and (folder / INSTAGRAM).exists() and a.get("instagram_sha256") != sha256(folder / INSTAGRAM):
        raise Blocked("the Instagram version changed after it was approved; review it again")
    if a["metadata_sha256"] != _mh(metadata):
        raise Blocked("the metadata changed after it was approved; review it again")
    check_metadata(metadata)
    return p


def confirm_account(actual, expected, cfg):
    """The credentials decide where an upload lands, so ask the platform who they belong to."""
    if actual in cfg["never_publish_to"]:
        raise Blocked("these credentials belong to one of your older channels; nothing was uploaded")
    if actual != expected:
        raise Blocked("these credentials belong to a different account than config/publishing.yaml names; nothing was uploaded")


def in_order(platform, episode, ledger):
    """Every episode ends on a question that the next one answers, so ep02 never goes out before ep01."""
    m = re.fullmatch(r"ep(\d+)(?:_\w+)?", episode)
    if m and int(m[1]) > 1:
        before = f"ep{int(m[1]) - 1:0{len(m[1])}d}"  # also when it has a name, such as ep02_amma
        if not any(re.fullmatch(rf"{platform}:{before}(_\w+)?", k) and r.get("state") == "published" for k, r in ledger.d.items()):
            raise Blocked(f"{before} has not been published yet; approve it first")


def chosen_time(meta, p, now=None):
    """The owner's own time for this one episode: `publish_at: "2027-01-01 19:21"` in its metadata, in the channel's time zone."""
    if not meta.get("publish_at") or p["privacy"] != "public":
        return None
    d = datetime.strptime(str(meta["publish_at"]), "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo(p["schedule"]["timezone"]))
    if d < (now or datetime.now(timezone.utc)) + timedelta(minutes=p["schedule"].get("notice_minutes", 60)):
        raise Blocked("publish_at is in the past or too close; choose a later time")
    return _utc(d)


def next_slot(p, ledger, now=None):
    """The next evening that has no episode yet, as UTC text for YouTube's own timer. None: publish straight away."""
    c = p.get("schedule")
    if not c or p["privacy"] != "public":
        return None
    now = now or datetime.now(timezone.utc)
    h, m = map(int, c["time"].split(":"))
    d = now.astimezone(ZoneInfo(c["timezone"])).replace(hour=h, minute=m, second=0, microsecond=0)
    taken = {r.get("publish_at") for r in ledger.d.values()}
    while d < now + timedelta(minutes=c.get("notice_minutes", 60)) or _utc(d) in taken:
        d += timedelta(days=1)
    return _utc(d)


def _utc(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class Ledger:
    """Publication history in private storage. An upload is recorded before it starts, so a crash can never cause a repeat."""

    def __init__(self, path):
        self.path = Path(path)
        self.d = json.loads(self.path.read_text()) if self.path.exists() else {}

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        t = self.path.with_suffix(".tmp")
        t.write_text(json.dumps(self.d, indent=2, sort_keys=True))
        t.replace(self.path)

    def begin(self, platform, episode, sha):
        """'new', 'resume' (with saved state) or 'done'."""
        for k, r in self.d.items():
            pl, e = k.split(":", 1)
            if pl == platform and r["video_sha256"] == sha and e != episode and r["state"] != "failed_before_upload":
                raise Blocked(f"the same video was already used for episode '{e}'")
        r = self.d.get(f"{platform}:{episode}")
        if r is None or r["state"] == "failed_before_upload":
            self.d[f"{platform}:{episode}"] = {"state": "started", "video_sha256": sha, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
            self._save()
            return "new", {}
        if r["state"] == "published":
            return "done", r
        if r["video_sha256"] != sha:
            raise Blocked("a different version of this episode is already part-way through publishing")
        if r.get("resume"):
            return "resume", r
        raise Blocked("an earlier attempt stopped at an unknown point. Check the channel by hand, then clear this entry; refusing to risk a double upload")

    def update(self, platform, episode, **kw):
        self.d[f"{platform}:{episode}"].update(kw)
        self._save()

    def approve(self, episode, tag, rec):
        """Remembers what the owner approved, so that Instagram can post exactly that later, at the same time as YouTube."""
        self.d[f"approved:{episode}"] = {"release": tag, **{k: rec[k] for k in ("at", "reviewer", "video_sha256", "metadata_sha256", "instagram_sha256") if k in rec}}
        self._save()

    def due(self, now=None, late_minutes=0):
        """The oldest approved episode that is public on YouTube (or will be within late_minutes) and not on Instagram yet."""
        now = (now or datetime.now(timezone.utc)) + timedelta(minutes=late_minutes)
        for k in sorted(k for k in self.d if k.startswith("approved:")):
            e = k.split(":", 1)[1]
            yt, ig = self.d.get(f"youtube:{e}", {}), self.d.get(f"instagram:{e}", {})
            if yt.get("state") == "published" and (yt.get("publish_at") or "") <= _utc(now) and ig.get("state") != "published":
                return e, self.d[k]["release"], yt.get("publish_at")
        return None
