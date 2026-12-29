import base64
import json
import shutil
import subprocess

import pytest

from studio.audio_engine import elevenlabs as E
from studio.audio_engine import mix, visemes
from studio.subtitle_engine import ass

CFG = {"speech_model": "m", "language": "te", "credits_per_character": 1, "credits_per_sound_second": 40, "credits_per_music_second": 30, "max_credits_per_episode": 100}
VOICE = {"name": "n", "voice_id": "v1"}


def reply(text="అమ్మ"):
    n = len(text)
    return json.dumps({"audio_base64": base64.b64encode(b"mp3").decode(), "alignment": {"characters": list(text), "character_start_times_seconds": [i * .1 for i in range(n)], "character_end_times_seconds": [i * .1 + .1 for i in range(n)]}}).encode()


def client(tmp_path, send):
    return E.ElevenLabs(tmp_path, CFG, send=send, sleep=lambda s: None, key="test-key")


def test_cache_means_the_same_line_is_paid_once(tmp_path):
    calls = []
    c = client(tmp_path, lambda *a: calls.append(a) or (200, {}, reply()))
    c.speech("ep", VOICE, "అమ్మ")
    c.speech("ep", VOICE, "అమ్మ")
    assert len(calls) == 1 and c.spent("ep") == 4


def test_rate_limit_is_retried_using_retry_after(tmp_path):
    seq, waits = [(429, {"retry-after": "3"}, b"{}"), (503, {}, b"{}"), (200, {}, reply())], []
    c = E.ElevenLabs(tmp_path, CFG, send=lambda *a: seq.pop(0), sleep=waits.append, key="k")
    c.speech("ep", VOICE, "అమ్మ")
    assert waits[0] == 3 and len(waits) == 2


def test_budget_stops_before_spending(tmp_path):
    c = client(tmp_path, lambda *a: pytest.fail("must not call the API"))
    with pytest.raises(E.BudgetExceeded):
        c.speech("ep", VOICE, "అ" * 101)


def test_cloned_voice_needs_consent(tmp_path):
    c = client(tmp_path, lambda *a: pytest.fail("must not call the API"))
    with pytest.raises(RuntimeError, match="consent"):
        c.speech("ep", VOICE | {"cloned": True, "consent": "pending"}, "అమ్మ")


def test_errors_never_contain_the_key(tmp_path):
    c = client(tmp_path, lambda *a: (401, {}, b'{"detail":{"status":"invalid_api_key"}}'))
    with pytest.raises(Exception) as e:
        c.speech("ep", VOICE, "అమ్మ")
    assert "test-key" not in str(e.value)


def test_telugu_visemes():
    t = "అమ్మ పూవు"
    q = visemes.cues(list(t), [i * .1 for i in range(len(t))], [i * .1 + .1 for i in range(len(t))])
    names = [x[2] for x in q]
    assert names[0] == "vis_aa" and "vis_mm" in names and "vis_oo" in names
    assert all(b > a for a, b, *_ in q) and [x[0] for x in q] == sorted(x[0] for x in q)


def test_delivery_tags_are_not_spoken_or_shown():
    t = "[softly] అమ్మ"
    s, e = [i * .1 for i in range(len(t))], [i * .1 + .1 for i in range(len(t))]
    assert min(x[0] for x in visemes.cues(list(t), s, e)) >= .9
    assert ass.words({"characters": list(t), "character_start_times_seconds": s, "character_end_times_seconds": e}, 0)[0][0] == "అమ్మ"


def test_subtitles_fit_and_cannot_inject(tmp_path):
    ws = [(w, i * .4, i * .4 + .35) for i, w in enumerate("ఆ రోజు సాయంత్రం బడి నుంచి ఇంటికి వస్తుంటే ఆకాశంలో ఒక గాలిపటం కనిపించింది".split())]
    cs = ass.chunks(ws)
    assert not ass.overflow(cs) and all(a[2] <= b[1] + 1e-6 for a, b in zip(cs, cs[1:]))
    assert "{" not in ass._safe("{\\pos(0,0)}x")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
def test_mix_ducks_music_and_never_clips(tmp_path):
    v, m = tmp_path / "v.wav", tmp_path / "m.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=300:d=2", "-af", "volume=0.9", str(v)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=900:d=3", "-af", "volume=0.9", str(m)], check=True)
    plan = {"lines": [{"file": str(v), "start": 2.0}], "sounds": [], "music": {"file": str(m), "gain_db": -12}}
    out = mix.mix(plan, 6.0, tmp_path / "o.wav", mix.cfg())
    assert abs(mix.duration(out) - 6) < 0.02 and mix.loudness(out)["true_peak"] <= -0.9

    def band(a, b):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-ss", str(a), "-t", str(b - a), "-i", str(out), "-af", "bandpass=f=900:w=60,volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        return float(r.split("mean_volume:")[1].split("dB")[0])

    assert band(2.6, 3.8) < band(0.9, 1.9) - 4  # music drops while someone speaks


def test_estimate_counts_everything():
    ep = {"shots": [{"duration": 5, "lines": [{"text": "abcd"}], "sounds": [{"prompt": "x", "duration": 2}]}], "music": {"prompt": "m", "duration": 10}}
    assert E.estimate(ep, CFG)["total"] == 4 + 80 + 300


def test_owner_voice_is_never_stored_in_the_open(tmp_path):
    import base64
    import json

    from studio.audio_engine.elevenlabs import ElevenLabs

    reply = json.dumps({"audio_base64": base64.b64encode(b"x").decode(), "alignment": {"characters": []}}).encode()
    c = ElevenLabs(tmp_path, {"max_credits_per_episode": 99, "speech_model": "m", "language": "te", "credits_per_character": 1}, send=lambda *a, **k: (200, {}, reply), key="k")
    mp3, _ = c.speech("ep", VOICE | {"cloned": True, "consent": "granted"}, "అమ్మ")
    assert mp3.parent == tmp_path / "private" and not list(tmp_path.glob("*.mp3"))


def test_a_second_line_never_stretches_the_shot_before():
    from studio.audio_engine.mix import fit

    ep = {"video": {"fps": 24}, "shots": [{"id": "s01a_x", "duration": 2.0}, {"id": "s01b_x", "duration": 5.0, "lines": [{"voice": "n", "text": "a", "at": 0}, {"voice": "m", "character": "m", "text": "b", "at": 2.0}]}]}
    fit(ep, lambda ln: {"a": 4.4, "b": 2.4}[ln["text"]])
    assert ep["shots"][0]["duration"] == 2.0 and 6.9 < ep["shots"][1]["duration"] < 7.3
