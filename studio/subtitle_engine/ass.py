"""Telugu subtitles from real speech timings, shaped by libass/HarfBuzz."""
from __future__ import annotations

import re

from ..paths import REPO

FONT = REPO / "assets/fonts/NotoSansTelugu.ttf"
W, H, MARGIN, SIZE = 1080, 1920, 90, 62
BREAK = re.compile(r"[.!?।,;…]$")


def words(alignment, offset):
    out, cur, a, end, tag = [], "", None, 0.0, False
    for c, s, e in zip(alignment["characters"], alignment["character_start_times_seconds"], alignment["character_end_times_seconds"]):
        if c == "[":
            tag = True
        if tag:
            tag = c != "]"
            continue
        if c.isspace():
            if cur:
                out.append((cur, a + offset, end + offset))
            cur, a = "", None
            continue
        a = s if a is None else a
        cur, end = cur + c, e
    if cur:
        out.append((cur, a + offset, end + offset))
    return out


def width(text, size=SIZE):
    """Conservative: unshaped advance is never narrower than the shaped Telugu cluster."""
    from PIL import ImageFont

    return ImageFont.truetype(str(FONT), size, layout_engine=ImageFont.Layout.BASIC).getlength(text)


def chunks(ws, max_words=4, max_width=W - 2 * MARGIN):
    out, cur = [], []
    for w in ws:
        if cur and (len(cur) >= max_words or width(" ".join(x[0] for x in cur + [w])) > max_width or w[1] - cur[-1][2] > 0.6):
            out.append(cur)
            cur = []
        cur.append(w)
        if BREAK.search(w[0]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    res = [[" ".join(x[0] for x in c), c[0][1], c[-1][2] + 0.12] for c in out]
    for a, b in zip(res, res[1:]):
        a[2] = min(a[2], b[1])
    return [tuple(r) for r in res]


def overflow(cs):
    return [t for t, _, _ in cs if width(t) > W - 2 * MARGIN]


def _ts(t):
    cs = max(round(t * 100), 0)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _safe(t):
    return re.sub(r"[{}\\\r\n]", " ", t)  # no ASS override codes from story text


def write(plan, path):
    cs = [c for ln in plan["lines"] for c in chunks(words(ln["alignment"], ln["start"]))]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Alignment, MarginL, MarginR, MarginV, BorderStyle, Outline, Shadow, Encoding
Style: Te,Noto Sans Telugu,{SIZE},&H00F4FBFF,&H00182038,&H80000000,-1,2,{MARGIN},{MARGIN},430,1,5,2,1

[Events]
Format: Layer, Start, End, Style, Text
"""
    path.write_text(head + "".join(f"Dialogue: 0,{_ts(a)},{_ts(b)},Te,{{\\fad(70,50)}}{_safe(t)}\n" for t, a, b in cs), "utf-8")
    return cs


def write_srt(cs, path):
    def ts(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    path.write_text("".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n\n" for i, (t, a, b) in enumerate(cs, 1)), "utf-8")
