"""No network: a fake platform proves that uploads cannot repeat, go to an old channel, or skip approval."""
import json
from datetime import datetime, timezone

import pytest

from studio.publishing_engine import guard, instagram, youtube
from studio.quality_engine.checks import HUMAN_ITEMS

META = {"title": "గాలిపటం", "description": "d", "caption": "c #telugu", "made_for_kids": False, "altered_or_synthetic": False}
CFG = {"platforms": {"youtube": {"enabled": True, "account_id": "UCnew", "privacy": "private", "category_id": "24"},
                     "instagram": {"enabled": True, "account_id": "999", "graph_version": "v25.0"}}, "never_publish_to": ["UCold"]}


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "final.mp4").write_bytes(b"video" * 100)
    guard.approve(tmp_path, "Anil", META, HUMAN_ITEMS, {"ok": True})
    return tmp_path


def test_only_the_new_channel_can_receive_uploads():
    c = guard.config()
    assert c["platforms"]["youtube"]["account_id"] == "UCin4V4QhxcGc0kCoD5TkSgw"
    assert len(c["never_publish_to"]) == 3 and c["platforms"]["youtube"]["account_id"] not in c["never_publish_to"]
    assert c["platforms"]["instagram"]["account_id"] == "17841433766834954"  # @naaprayanamworld


def test_approval_required_and_voided_by_change(folder):
    assert guard.verify(folder, META, "youtube", CFG)
    with pytest.raises(guard.Blocked, match="metadata changed"):
        guard.verify(folder, META | {"title": "x"}, "youtube", CFG)
    (folder / "final.mp4").write_bytes(b"other")
    with pytest.raises(guard.Blocked, match="video changed"):
        guard.verify(folder, META, "youtube", CFG)


def test_cannot_approve_with_failures_or_partial_review(tmp_path):
    (tmp_path / "final.mp4").write_bytes(b"v")
    with pytest.raises(guard.Blocked):
        guard.approve(tmp_path, "Anil", META, HUMAN_ITEMS, {"ok": False})
    with pytest.raises(guard.Blocked):
        guard.approve(tmp_path, "Anil", META, HUMAN_ITEMS[:2], {"ok": True})


class FakeYouTube:
    def __init__(self, channel="UCnew", die_on_upload=False):
        self.channel, self.die, self.videos, self.data = channel, die_on_upload, [], b""

    def __call__(self, method, url, headers, body):
        if "/channels" in url:
            return 200, {}, json.dumps({"items": [{"id": self.channel}]}).encode()
        if "uploadType=resumable" in url:
            return 200, {"location": "https://up/1"}, b""
        if url == "https://up/1":
            if headers["Content-Range"].startswith("bytes */"):
                if self.videos:
                    return 200, {}, b'{"id":"vid1"}'
                return 308, ({"range": f"bytes=0-{len(self.data) - 1}"} if self.data else {}), b""
            if self.die:
                self.die, self.data = False, body[:200]
                raise OSError("connection lost")
            self.data += body
            self.videos.append(self.data)
            return 200, {}, b'{"id":"vid1"}'
        return 200, {}, b"{}"


def yt(folder, fake, ep="e1"):
    return youtube.publish(folder / "final.mp4", None, META, CFG["platforms"]["youtube"], CFG, guard.Ledger(folder / "l.json"), ep, guard.sha256(folder / "final.mp4"), tok="t", send=fake, sleep=lambda s: None)


def test_upload_happens_exactly_once(folder):
    f = FakeYouTube()
    assert yt(folder, f)["state"] == "published"
    assert yt(folder, f)["id"] == "vid1" and len(f.videos) == 1


def test_interrupted_upload_resumes_without_duplicate(folder):
    f = FakeYouTube(die_on_upload=True)
    with pytest.raises(Exception):  # noqa: B017
        yt(folder, f)
    assert yt(folder, f)["state"] == "published"
    assert f.videos == [(folder / "final.mp4").read_bytes()]


@pytest.mark.parametrize("ch,msg", [("UCold", "older channels"), ("UCsomeone", "different account")])
def test_wrong_credentials_upload_nothing(folder, ch, msg):
    f = FakeYouTube(ch)
    with pytest.raises(guard.Blocked, match=msg):
        yt(folder, f)
    assert not f.videos
    assert yt(folder, FakeYouTube())["state"] == "published"  # fixing the credentials lets it proceed


def test_same_video_cannot_be_posted_as_another_episode(folder):
    yt(folder, FakeYouTube())
    with pytest.raises(guard.Blocked, match="already used"):
        yt(folder, FakeYouTube(), "e2")


def test_instagram_publishes_once(folder):
    n = {"publish": 0}

    def fake(method, url, headers, body):
        if "media_publish" in url:
            n["publish"] += 1
            return 200, {}, b'{"id":"m1"}'
        if "fields=id,username" in url:
            return 200, {}, b'{"id":"999","username":"x"}'
        if "status_code" in url:
            return 200, {}, b'{"status_code":"FINISHED"}'
        return 200, {}, b'{"id":"c1"}'

    for _ in range(2):
        r = instagram.publish(folder / "final.mp4", None, META, CFG["platforms"]["instagram"], CFG, guard.Ledger(folder / "l.json"), "e1", "sha", tok="EAAt", send=fake, sleep=lambda s: None)
    assert r["state"] == "published" and n["publish"] == 1


SLOT = {"privacy": "public", "schedule": {"time": "19:30", "timezone": "Asia/Kolkata", "notice_minutes": 60}}


def test_slot_is_the_next_free_evening_in_india(tmp_path):
    led = guard.Ledger(tmp_path / "l.json")
    t = lambda h, m=0: datetime(2026, 12, 29, h, m, tzinfo=timezone.utc)
    assert guard.next_slot(SLOT, led, t(9)) == "2026-12-29T14:00:00Z"
    assert guard.next_slot(SLOT, led, t(13, 30)) == "2026-12-30T14:00:00Z"  # less than an hour left
    led.d["youtube:ep01"] = {"state": "published", "publish_at": "2026-12-29T14:00:00Z"}
    assert guard.next_slot(SLOT, led, t(9)) == "2026-12-30T14:00:00Z"  # one episode an evening
    assert guard.next_slot(SLOT | {"privacy": "private"}, led, t(9)) is None


def test_scheduled_upload_stays_private_until_its_time(folder):
    seen = {}
    fake = FakeYouTube()

    def send(method, url, headers, body):
        if "uploadType=resumable" in url:
            seen.update(body["status"])
        return fake(method, url, headers, body)

    r = youtube.publish(folder / "final.mp4", None, META, CFG["platforms"]["youtube"] | SLOT, CFG, guard.Ledger(folder / "l.json"), "ep01", guard.sha256(folder / "final.mp4"), tok="t", send=send, sleep=lambda s: None)
    assert seen["privacyStatus"] == "private" and seen["publishAt"] == r["publish_at"]


def test_episodes_go_out_in_order(tmp_path):
    led = guard.Ledger(tmp_path / "l.json")
    guard.in_order("youtube", "ep01", led)
    with pytest.raises(guard.Blocked, match="ep01"):
        guard.in_order("youtube", "ep02", led)
    led.d["youtube:ep01"] = {"state": "published"}
    guard.in_order("youtube", "ep02", led)


def test_instagram_version_is_covered_by_the_approval(tmp_path):
    (tmp_path / "final.mp4").write_bytes(b"a")
    (tmp_path / guard.INSTAGRAM).write_bytes(b"b")
    guard.approve(tmp_path, "Anil", META, HUMAN_ITEMS, {"ok": True})
    assert guard.verify(tmp_path, META, "instagram", CFG)
    (tmp_path / guard.INSTAGRAM).write_bytes(b"c")
    with pytest.raises(guard.Blocked, match="Instagram version"):
        guard.verify(tmp_path, META, "instagram", CFG)


def test_instagram_follows_youtube_and_needs_the_saved_approval(tmp_path):
    led = guard.Ledger(tmp_path / "l.json")
    t = lambda h, m=0: datetime(2026, 12, 29, h, m, tzinfo=timezone.utc)
    led.d["youtube:ep01"] = {"state": "published", "publish_at": "2026-12-29T14:00:00Z", "video_sha256": "a"}
    assert led.due(t(15)) is None  # no saved approval
    led.approve("ep01", "ep01-r9", {"at": "x", "reviewer": "Anil", "video_sha256": "a", "metadata_sha256": "b", "instagram_sha256": "c", "checklist": []})
    assert led.due(t(13, 35)) is None
    assert led.due(t(13, 35), 45) == ("ep01", "ep01-r9", "2026-12-29T14:00:00Z")
    led.d["instagram:ep01"] = {"state": "published", "video_sha256": "c"}
    assert led.due(t(15)) is None


def test_instagram_uses_the_designed_cover(folder):
    seen = {}

    def fake(method, url, headers, body):
        if url.endswith("/media"):
            seen.update(body)
        if "fields=id,username" in url:
            return 200, {}, b'{"id":"999"}'
        if "status_code" in url:
            return 200, {}, b'{"status_code":"FINISHED"}'
        return 200, {}, b'{"id":"c1"}'

    instagram.publish(folder / "final.mp4", None, META | {"cover_url": "https://x/ep01.thumb.jpg"}, CFG["platforms"]["instagram"], CFG, guard.Ledger(folder / "l.json"), "e1", "sha", tok="EAAt", send=fake, sleep=lambda s: None)
    assert seen["cover_url"].endswith("ep01.thumb.jpg") and "thumb_offset" not in seen


def test_a_named_episode_counts_as_the_one_before(tmp_path):
    led = guard.Ledger(tmp_path / "l.json")
    with pytest.raises(guard.Blocked, match="ep02"):
        guard.in_order("instagram", "ep03", led)
    led.d["instagram:ep02_amma"] = {"state": "published"}
    guard.in_order("instagram", "ep03", led)
    with pytest.raises(guard.Blocked, match="ep02"):
        guard.in_order("youtube", "ep03_x", led)


def test_check_opens_only_the_new_account():
    fake = lambda i: lambda *a: (200, {}, json.dumps({"id": i, "username": "np"}).encode())
    p = CFG["platforms"]["instagram"]
    assert instagram.check(p, CFG, tok="EAAt", send=fake("999")) == "np"
    with pytest.raises(guard.Blocked):
        instagram.check(p, CFG, tok="EAAt", send=fake("1"))


def test_overlapping_runs_keep_each_others_history():
    import importlib.util

    spec = importlib.util.spec_from_file_location("merge_history", guard.REPO / "scripts/merge_history.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.merge({"a": 1}, {"a": 1, "instagram:x": 2}, {"a": 5, "youtube:y": 3}) == {"a": 5, "youtube:y": 3, "instagram:x": 2}


def test_instagram_login_key_posts_from_a_link(folder, monkeypatch):
    calls, seen = [], {}

    def fake(method, url, headers, body):
        calls.append(url)
        assert url.startswith("https://graph.instagram.com/")
        if url.endswith("/999/media"):
            seen.update(body)
        if "/me?" in url:
            return 200, {}, b'{"user_id":"999","username":"np"}'
        return 200, {}, b'{"id":"c1","status_code":"FINISHED"}'

    p, led = CFG["platforms"]["instagram"], guard.Ledger(folder / "l.json")
    go = lambda e, sha: instagram.publish(folder / "final.mp4", None, META, p, CFG, led, e, sha, tok="IGx", send=fake, sleep=lambda s: None)
    with pytest.raises(guard.Blocked, match="NP_VIDEO_URL"):
        go("e1", "a")
    monkeypatch.setenv("NP_VIDEO_URL", "https://signed/x")
    assert go("e1", "a")["state"] == "published"
    assert seen["video_url"] == "https://signed/x" and "upload_type" not in seen
    with pytest.raises(guard.Blocked, match="different account"):
        instagram.check(p | {"account_id": "5"}, CFG, tok="IGx", send=fake)
