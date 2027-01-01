"""python -m studio <command>. Run with --help for the list."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

from .paths import REPO, inside, private_root
from .storyboard_engine import loader


def _out(a, ep):
    if a.out:
        return inside(a.out, REPO / "build", private_root())
    return (REPO / "build" if ep["source"]["kind"] == "fictional_demo" or ep["source"].get("public_release") else private_root() / "build") / ep["id"]


def _client():
    from .audio_engine.elevenlabs import ElevenLabs
    from .audio_engine.mix import cfg

    return ElevenLabs(private_root() / "audio_cache", cfg())


def _say(x):
    print(x if isinstance(x, str) else json.dumps(x, indent=2, ensure_ascii=False), flush=True)


def main(argv=None):
    p = argparse.ArgumentParser(prog="studio")
    s = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, help_, ep=True):
        c = s.add_parser(name, help=help_)
        if ep:
            c.add_argument("episode")
            c.add_argument("--out")
            c.add_argument("--public", action="store_true", help="refuse anything that is not fictional demo data")
        return c

    cmd("validate", "check an episode file")
    c = cmd("cost", "estimate cost by category")
    c.add_argument("--mode", default="production"); c.add_argument("--runners", type=int, default=1)
    cmd("audio", "generate voice, sound and music (uses ElevenLabs credits)").add_argument("--approve-credits", action="store_true")
    c = cmd("render", "render missing frames (resumes automatically)")
    c.add_argument("--mode", default="preview"); c.add_argument("--shard", default="0/1", help="i/n: render the i-th of n equal parts"); c.add_argument("--quiet", action="store_true"); c.add_argument("--part", help="shot:i/n, one piece from `parts`")
    cmd("parts", "list independent pieces of rendering work as JSON").add_argument("--mode", default="final")
    cmd("sculpt", "prepare the characters and animals of an episode, so that no renderer has to")
    c = cmd("assemble", "build the MP4, subtitles and thumbnail")
    c.add_argument("--label"); c.add_argument("--thumb-at", type=float); c.add_argument("--platform", choices=["youtube", "instagram", "both"], default="youtube", help="which closing line the end screen shows")
    cmd("qc", "write the quality report").add_argument("--allow-silent", action="store_true")
    cmd("blend", "save an editable .blend with baked animation")
    c = cmd("approve", "record your approval of the final video and metadata")
    c.add_argument("--reviewer", required=True); c.add_argument("--metadata", required=True); c.add_argument("--yes-to-all-human-checks", action="store_true", required=True); c.add_argument("--release", default="", help="remember the approval for this release")
    c = cmd("publish", "publish an approved episode")
    c.add_argument("--platform", choices=["youtube", "instagram"], required=True); c.add_argument("--metadata", required=True); c.add_argument("--confirm", required=True, help='type: PUBLISH <episode id>')
    c = cmd("due", "the next approved episode for Instagram, as: episode release time", ep=False); c.add_argument("--within", type=int, default=0, help="also one that is due within this many minutes")
    cmd("check-instagram", "test the Instagram connection (posts nothing)", ep=False).add_argument("--refresh", action="store_true", help="also renew a 60-day key")
    cmd("repo-check", "secrets and licence checks for CI", ep=False)
    cmd("voices", "list voice labels (spends nothing)", ep=False).add_argument("--extra", default="")
    cmd("credits", "show the live ElevenLabs balance", ep=False).add_argument("--quiet", action="store_true", help="only say whether the key works")
    cmd("memory-new", "start a private memory file", ep=False).add_argument("name")
    c = cmd("memory-check", "list what is still missing from a memory", ep=False); c.add_argument("file")
    c = cmd("draft", "draft a storyboard with an approved paid API", ep=False); c.add_argument("file")
    a = p.parse_args(argv)
    try:
        return run(a)
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def run(a):
    if a.cmd == "due":
        from .publishing_engine import guard
        from .quality_engine.checks import HUMAN_ITEMS

        led = guard.Ledger(private_root() / "publications.json")
        d = led.due(late_minutes=a.within) if guard.config()["platforms"]["instagram"]["enabled"] else None
        if d:  # put the owner's saved approval back beside the video; publish checks it against the files again
            f = REPO / "build" / d[0] / "approval.json"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(led.d[f"approved:{d[0]}"] | {"checklist": HUMAN_ITEMS}))
            _say(" ".join(d))
        return 0
    if a.cmd == "check-instagram":
        from .publishing_engine import guard, instagram

        cfg = guard.config()
        _say(f"Instagram is connected: @{instagram.check(cfg['platforms']['instagram'], cfg, refresh=a.refresh)}")
        return 0
    if a.cmd == "repo-check":
        from .quality_engine.checks import licence_checks, secret_scan

        r = [secret_scan(), licence_checks()]
        _say(r)
        return int(any(x["status"] == "fail" for x in r))
    if a.cmd == "voices":
        from .audio_engine.voicelist import show

        show([x for x in a.extra.split(",") if x])
        return 0
    if a.cmd == "credits":
        r = _client().subscription()
        _say("The ElevenLabs key works." if a.quiet else r)
        return 0
    if a.cmd.startswith("memory") or a.cmd == "draft":
        from .story_engine import memory

        if a.cmd == "memory-new":
            _say(f"Fill this in, in your own words: {memory.new(a.name)}")
            return 0
        m = memory.load(a.file)
        if a.cmd == "memory-check":
            q = memory.missing(m)
            _say("Complete." if not q else "Still needed:\n  - " + "\n  - ".join(q))
            return 0
        from .story_engine.providers import Drafter

        ep = Drafter(private_root() / "llm_cache").draft(m, Path(a.file).name)
        out = private_root() / "episodes" / f"{ep['id']}.yaml"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(yaml.safe_dump(ep, allow_unicode=True, sort_keys=False), "utf-8")
        _say(f"Draft saved to {out}. Check every fact, answer source.open_questions, then set facts_confirmed: true.")
        return 0

    ep = loader.load(a.episode, public=a.public or os.environ.get("NP_PUBLIC_CI") == "1")
    out = _out(a, ep)
    if a.cmd == "validate":
        _say(f"valid: {len(ep['shots'])} shots, {sum(s['duration'] for s in ep['shots']):.2f}s")
        return 0
    if a.cmd == "cost":
        from .costs import report

        _say(report(ep, a.mode, a.runners))
        return 0
    if a.cmd == "sculpt":
        from concurrent.futures import ProcessPoolExecutor

        from .character_engine import body, pets

        with ProcessPoolExecutor() as pool:
            list(pool.map(body.build_parts, [loader.load_character(c) for c in ep["characters"]]))
            list(pool.map(pets.sculpt_cached, sorted({x["kind"] for s in ep["shots"] for x in s.get("animals", [])})))
        return 0
    out.mkdir(parents=True, exist_ok=True)
    pf = out / "audio_plan.json"
    has_audio = bool(ep.get("music")) or any(s.get("lines") or s.get("sounds") for s in ep["shots"])
    plan = json.loads(pf.read_text("utf-8")) if pf.exists() else None
    for s in ep["shots"]:  # shots that were lengthened to hold the recorded words
        s["duration"] = (plan or {}).get("fitted", {}).get(s["id"], s["duration"])
    if a.cmd == "audio":
        from .audio_engine import elevenlabs, mix

        est = elevenlabs.estimate(ep, mix.cfg())
        _say({"estimated_credits": est})
        if not a.approve_credits:
            _say("Nothing was generated. Add --approve-credits to spend up to this estimate.")
            return 0
        plan = mix.generate(ep, _client())
        pf.write_text(json.dumps(plan, ensure_ascii=False), "utf-8")
        mix.mix(plan, sum(n for *_, n in loader.timeline(ep)) / ep["video"]["fps"], out / "mix.wav")
        return 0
    if a.cmd in ("render", "parts"):
        from .render_engine.render import MODES, parts, render_frames, render_part

        if a.mode not in MODES:
            raise ValueError(f"mode must be one of {', '.join(MODES)}")
        i, n = map(int, getattr(a, "shard", "0/1").split("/"))
        if not 0 <= i < n <= 256:
            raise ValueError("shard must look like 0/8")
        speech = key = None
        if plan:
            from .audio_engine.mix import speech_cues

            speech = speech_cues(plan)
            key = [[list(k), v] for k, v in speech.items()]
        if a.cmd == "parts":
            print(json.dumps(parts(ep, a.mode, speech)))
            return 0
        if a.part:
            shot, _, piece = a.part.partition(":")
            _say(render_part(ep, a.mode, out, shot, piece or "0/1", speech, (lambda *_: None) if a.quiet else _say))
            return 0
        _say(render_frames(ep, a.mode, out, shard=(i, n), speech=speech, speech_key=key, log=(lambda *_: None) if a.quiet else _say))
        return 0
    if a.cmd == "assemble":
        from .render_engine.encode import assemble, thumbnail
        from .render_engine.render import collect
        from .subtitle_engine import ass

        collect(ep, out)
        cards, fps, total = ass.titles(ep), ep["video"]["fps"], sum(n for *_, n in loader.timeline(ep))
        wav = out / "mix.wav"
        if has_audio and not wav.exists():
            _say("note: audio has not been generated, so this video is silent")
        shared = out / "segments"
        for who in ["youtube", "instagram"] if a.platform == "both" else [a.platform]:
            ends, words = ass.end_cards(ep, who), None
            if who == "instagram" and a.platform == "both" and not ends:
                continue
            if cards or ends or (plan and plan["lines"]):
                from .subtitle_engine import paint

                cs = ass.write(plan, out / "subtitles.ass", cards, ends)
                if cs:
                    ass.write_srt(cs, out / "subtitles.srt")
                words = out / f"words_{who}"
                paint.track(words, total / fps, fps, cs, cards, ends)
            v = assemble(ep, out / "frames", out / ("final.mp4" if who == "youtube" or not ends else f"final_{who}.mp4"), wav if wav.exists() else None, words, label=a.label, shared=shared)
            if who == "youtube" or a.platform != "both":
                thumbnail(v, a.thumb_at if a.thumb_at is not None else total / fps * 0.6, out / "thumbnail.jpg")
            _say(str(v))
        import shutil

        shutil.rmtree(shared, ignore_errors=True)
        return 0
    if a.cmd == "qc":
        from .quality_engine.checks import report
        from .subtitle_engine import ass

        cues = [c for ln in plan["lines"] for c in ass.chunks(ass.words(ln["alignment"], ln["start"]))] if plan else []
        prev = {}
        for d in (REPO / "examples/episodes", REPO / "episodes", private_root() / "episodes"):
            for f in d.glob("*.yaml") if d.exists() else []:
                o = yaml.safe_load(f.read_text("utf-8"))
                if isinstance(o, dict) and "shots" in o:
                    prev[o["id"]] = o
        r = report(ep, out / "final.mp4", cues, prev, expect_audio=not a.allow_silent)
        (out / "quality.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), "utf-8")
        for x in r["checks"]:
            _say(f"{x['status']:>11}  {x['check']}  {x['detail']}")
        return 0 if r["ok"] else 1
    if a.cmd == "blend":
        from .scene_engine.stage import Stage, set_key

        for i, k in enumerate(dict.fromkeys(set_key(s) for s in ep["shots"])):
            Stage(ep, k).save_blend(out / f"set_{i}.blend")
            _say(str(out / f"set_{i}.blend"))
        return 0

    from .publishing_engine import guard

    meta = yaml.safe_load(inside(a.metadata, REPO, private_root()).read_text("utf-8"))
    if a.cmd == "approve":
        from .quality_engine.checks import HUMAN_ITEMS

        rec = guard.approve(out, a.reviewer, meta, HUMAN_ITEMS, json.loads((out / "quality.json").read_text("utf-8")))
        if a.release:
            guard.Ledger(private_root() / "publications.json").approve(ep["id"], a.release, rec)
        _say(rec)
        return 0
    if ep["source"]["kind"] == "fictional_demo":
        raise guard.Blocked("the fictional demo is not for publishing")
    if a.confirm != f"PUBLISH {ep['id']}":
        raise guard.Blocked(f"confirmation must be exactly: PUBLISH {ep['id']}")
    from .publishing_engine import instagram, youtube

    cfg = guard.config()
    pl = guard.verify(out, meta, a.platform, cfg)
    mod = {"youtube": youtube, "instagram": instagram}[a.platform]
    ledger = guard.Ledger(private_root() / "publications.json")
    guard.in_order(a.platform, ep["id"], ledger)
    thumb, cover = REPO / f"episodes/thumbnails/{ep['id']}.jpg", os.environ.get("NP_COVER_BASE")  # a designed thumbnail replaces the frame
    thumb = thumb if thumb.exists() else out / "thumbnail.jpg"
    if a.platform == "instagram" and cover and thumb.parent.name == "thumbnails":
        meta = meta | {"cover_url": f"{cover}/{thumb.name}"}
    video = out / guard.INSTAGRAM if a.platform == "instagram" and (out / guard.INSTAGRAM).exists() else out / "final.mp4"
    r = mod.publish(video, thumb, meta, pl, cfg, ledger, ep["id"], guard.sha256(video))
    _say({k: r[k] for k in ("state", "id", "url", "publish_at", "thumbnail_error") if r.get(k)})
    return 0
