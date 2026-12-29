"""Cost estimate split by category. Prices are inputs, never assumptions of 'free' or 'unlimited'."""
from __future__ import annotations

from .audio_engine import elevenlabs
from .audio_engine.mix import cfg
from .story_engine.providers import config as story_cfg

# seconds per frame on 2 CPU cores with the village_lane set. Production is measured on GitHub's 4-core runners; review, half and final are scaled from
# local benchmarks (docs/rendering.md) and assume about a third of the running time is full 3D.
SECONDS = {"draft": 3.4, "half": 4.5, "preview": 13, "review": 40, "final": 21, "production": 126}


def report(ep, mode="production", runners=1, cores=4):
    n = sum(round(s["duration"] * ep["video"]["fps"]) for s in ep["shots"])
    cpu = n * SECONDS.get(mode, 126) * 2 / cores / 60
    st = story_cfg()
    return {
        "software_subscriptions": "Blender $0. ElevenLabs, ChatGPT and Claude: what you already pay; no new subscription needed.",
        "ai_api_usage": "$0 (manual mode)" if st["provider"] == "manual" else f"up to ${st['monthly_budget_usd']} a month (your limit)",
        "elevenlabs_credits_estimate": elevenlabs.estimate(ep, cfg()),
        "github_actions": f"~{cpu:.0f} runner-minutes for {n} frames ({cpu / runners:.0f} min wall time on {runners} runner(s)). Standard runners are free on public repositories; private repositories use your plan's minutes.",
        "gpu_rendering": "$0: not used. Any cloud GPU needs your approval first.",
        "storage": f"~{n * (1.1 if mode == 'preview' else 3.2):.0f} MB of temporary frames and ~{sum(s['duration'] for s in ep['shots']) * 1.6:.0f} MB for the final video.",
    }
