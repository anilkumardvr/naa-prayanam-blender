"""Telugu subtitles from real speech timings, shaped by libass/HarfBuzz."""
from __future__ import annotations

import re

from ..paths import REPO

FONT = REPO / "assets/fonts/NotoSansTelugu.ttf"
W, H, MARGIN, SIZE = 1080, 1920, 120, 68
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
    for a, b in zip(out, out[1:]):  # the last word of a sentence never stands alone when its neighbour can join it
        if len(b) == 1 and len(a) > 2 and not BREAK.search(a[-1][0]) and b[0][1] - a[-1][2] <= 0.6 and width(f"{a[-1][0]} {b[0][0]}") <= max_width:
            b.insert(0, a.pop())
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


def titles(ep):
    """[(text, subtitle, start, end, y)] for shots that carry a title card."""
    from ..storyboard_engine.loader import timeline

    fps, out = ep["video"]["fps"], []
    for s, f0, n in timeline(ep):
        t = s.get("title_card")
        if t:
            a = (f0 - 1) / fps
            out.append((t["text"], t.get("subtitle", ""), a + t.get("at", 0.3), a + n / fps, t.get("y", 0.26), t.get("above", "")))
    return out


def end_cards(ep, platform="youtube"):
    """The closing question and the call to action for one platform: (question, call to action, start, end)."""
    from ..storyboard_engine.loader import timeline

    fps, out = ep["video"]["fps"], []
    for s, f0, n in timeline(ep):
        c = s.get("end_card")
        if c:
            a = (f0 - 1) / fps
            out.append((c["question"], c[platform], a + c.get("at", 0.5), a + n / fps))
    return out


def _end(question, cta, a, b):
    q = wrap_card(question)
    return (f"Dialogue: 1,{_ts(a)},{_ts(b)},Title,{{\\an5\\pos({W // 2},{int(H * 0.24)})\\fs132\\fad(500,300)\\blur0.8}}{q}\n"
            f"Dialogue: 1,{_ts(a + 1.3)},{_ts(b)},Sub,{{\\an5\\pos({W // 2},{int(H * 0.775)})\\fs60\\bord4\\fad(400,300)}}{wrap_card(cta, 24)}\n")


def wrap_card(text, width=17):
    """Two balanced lines at most."""
    if len(text) <= width or len(text.split()) < 2:
        return _safe(text)
    w = text.split()
    k = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(" ".join(w[i:]))))
    return _safe(" ".join(w[:k])) + "\\N" + _safe(" ".join(w[k:]))


def write(plan, path, cards=(), ends=()):
    cs = [c for ln in (plan or {"lines": []})["lines"] if ln.get("caption", True) for c in chunks(words(ln["alignment"], ln["start"]))]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, Alignment, MarginL, MarginR, MarginV, BorderStyle, Outline, Shadow, Encoding
Style: Te,Noto Sans Telugu,{SIZE},&H00F4FBFF,&H00182038,&H80000000,-1,2,{MARGIN},{MARGIN},480,1,7,2,1
Style: Title,Ramabhadra,310,&H00EAF6FF,&H00203A6E,&H64101828,0,5,60,60,0,1,7,5,1
Style: Sub,Noto Sans Telugu,50,&H00EAF6FF,&H00203A6E,&H64101828,-1,5,60,60,0,1,3,2,1

[Events]
Format: Layer, Start, End, Style, Text
"""
    path.write_text(head + "".join(f"Dialogue: 0,{_ts(a)},{_ts(b)},Te,{{\\fad(70,50)}}{_safe(t)}\n" for t, a, b in cs) + "".join(_card(*c) for c in cards) + "".join(_end(*c) for c in ends), "utf-8")
    return cs


def _card(text, sub, a, b, y, above=""):
    """Fade in softly while settling to full size."""
    py = int(H * y)
    out = f"Dialogue: 1,{_ts(a)},{_ts(b)},Title,{{\\an5\\pos({W // 2},{py})\\fad(650,0)\\blur3\\fscx90\\fscy90\\t(0,1100,0.6,\\blur0.6\\fscx100\\fscy100)}}{_safe(text)}\n"
    if sub:
        out += f"Dialogue: 1,{_ts(a + 0.45)},{_ts(b)},Sub,{{\\an5\\pos({W // 2},{py + 235})\\fad(500,0)}}{_safe(sub)}\n"
    return out


def write_srt(cs, path):
    def ts(t):
        ms = round(t * 1000)
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    path.write_text("".join(f"{i}\n{ts(a)} --> {ts(b)}\n{t}\n\n" for i, (t, a, b) in enumerate(cs, 1)), "utf-8")
