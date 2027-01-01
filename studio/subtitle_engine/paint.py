"""Paint captions, titles and end screens as pictures, with full Telugu shaping (HarfBuzz through Pillow).

FFmpeg's own subtitle filter depends on how the machine's libass was built; on some, joined letters fall apart.
Pillow brings its own shaping engine, so every machine draws the same letters."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from ..paths import REPO

W, H = 1080, 1920
FONTS = {"caption": (REPO / "assets/fonts/NotoSansTelugu.ttf", 700), "title": (REPO / "assets/fonts/Ramabhadra.ttf", None)}
CAPTION = dict(font="caption", size=68, fill="#fffbf4", edge="#382018", stroke=7, shadow=(3, 4, 5, 0.65))
TITLE = dict(font="title", size=212, fill="#fff6ea", edge="#6e3a20", stroke=9, shadow=(6, 8, 7, 0.60))
SUB = dict(font="caption", size=54, fill="#fff6ea", edge="#4a2a1a", stroke=5, shadow=(3, 4, 5, 0.55))


def ready():
    return features.check("raqm")


@lru_cache(maxsize=32)
def _font(name, size):
    path, weight = FONTS[name]
    f = ImageFont.truetype(str(path), size, layout_engine=ImageFont.Layout.RAQM)
    if weight:
        f.set_variation_by_axes([weight if a["name"] in (b"Weight", "Weight") else a["default"] for a in f.get_variation_axes()])
    return f


def width(text, font="caption", size=64):
    return _font(font, size).getlength(text, language="te")


def lines_of(text, font, size, limit):
    """Balanced lines, two at most, that fit the width."""
    if width(text, font, size) <= limit * (1.3 if font == "title" and len(text) < 16 else 1.0) or " " not in text:  # a short title shrinks a little rather than breaking
        return [text]
    w = text.split()
    k = min(range(1, len(w)), key=lambda i: max(width(" ".join(w[:i]), font, size), width(" ".join(w[i:]), font, size)))
    return [" ".join(w[:k]), " ".join(w[k:])]


@lru_cache(maxsize=256)
def label(text, font, size, fill, edge, stroke, shadow, limit=W - 150):
    """RGBA picture of the text, cropped to it."""
    if not ready():
        raise RuntimeError("this Pillow has no Telugu shaping (raqm); captions would come out broken")
    ls = lines_of(text, font, size, limit)
    while max(width(x, font, size) for x in ls) > limit and size > 20:
        size = int(size * 0.95)
    f, pad = _font(font, size), stroke * 3 + 24
    step = int(size * (1.42 if font == "caption" else 1.22))
    w = int(max(width(x, font, size) for x in ls)) + 2 * pad
    h = step * len(ls) + int(size * 0.5) + 2 * pad
    ink = Image.new("L", (w, h), 0)
    body = Image.new("L", (w, h), 0)
    for i, x in enumerate(ls):
        at = ((w - width(x, font, size)) / 2, pad + i * step + size)
        ImageDraw.Draw(ink).text(at, x, font=f, fill=255, stroke_width=stroke, language="te", anchor="ls")
        ImageDraw.Draw(body).text(at, x, font=f, fill=255, language="te", anchor="ls")
    dx, dy, blur, dark = shadow
    sh = Image.new("L", (w, h), 0)
    sh.paste(ink, (dx, dy))
    sh = sh.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * dark))
    out = Image.new("RGBA", (w, h), (20, 12, 8, 0))
    out.putalpha(sh)
    for mask, col in ((ink, edge), (body, fill)):
        layer = Image.new("RGBA", (w, h), col)
        layer.putalpha(mask)
        out = Image.alpha_composite(out, layer)
    return out


def _put(frame, img, y, alpha=1.0, scale=1.0):
    if scale != 1.0:
        img = img.resize((max(int(img.width * scale), 1), max(int(img.height * scale), 1)), Image.LANCZOS)
    if alpha < 1:
        img = img.copy()
        img.putalpha(img.getchannel("A").point(lambda v: int(v * alpha)))
    frame.alpha_composite(img, (max((W - img.width) // 2, 0), max(int(y - img.height / 2), 0)))


def _fade(t, a, b, up, down=0.0):
    x = min((t - a) / up, 1.0) if up else 1.0
    if down:
        x = min(x, (b - t) / down)
    return round(max(min(x, 1.0), 0.0), 2)


def state(t, captions, titles, ends):
    """What is written on the picture at time t, as a hashable description (so equal frames are painted once)."""
    out = []
    for text, a, b in captions:
        if a <= t < b:
            out.append(("caption", text, 0.72, _fade(t, a, b, 0.07), 1.0))
    for text, sub, a, b, y, above in titles:
        if a <= t < b and text.strip() == "?":  # lands hard, then breathes
            out.append(("mark", "?", y, _fade(t, a, b, 0.06, 0.25), round(1.0 + 0.22 * max(1 - (t - a) / 0.16, 0) + 0.02 * (t - a), 3)))
        elif a <= t < b:
            if above:
                out.append(("sub", above, y - 0.085, _fade(t, a, b, 0.5), 1.0))
            k = _fade(t, a, b, 0.65)
            out.append(("title", text, y, k, round(0.92 + 0.08 * min((t - a) / 1.1, 1) ** 0.6, 3)))
            if sub and t >= a + 0.45:
                out.append(("sub", sub, y + 0.090, _fade(t, a + 0.45, b, 0.5), 1.0))
    for q, cta, a, b in ends:
        if a <= t < b:
            out.append(("question", q, 0.225, _fade(t, a, b, 0.5), 1.0))
            if t >= a + 1.3:
                out.append(("sub", cta, 0.80, _fade(t, a + 1.3, b, 0.4), 1.0))
    if any(k[0] == "question" for k in out):  # the last words and the invitation never share a place
        out = [k if k[0] != "caption" else ("caption", k[1], 0.68, *k[3:]) for k in out]
    return tuple(out)


MARK = dict(font="title", size=900, fill="#d3121b", edge="#2a0204", stroke=14, shadow=(10, 16, 26, 0.85))  # a lone "?" as title
STYLE = {"mark": MARK, "caption": CAPTION, "title": TITLE, "sub": SUB, "question": {**TITLE, "size": 122, "stroke": 7}}


def paint(what):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for kind, text, y, alpha, scale in what:
        # Reserve extra right-hand space for vertical-player controls; preserve centred title cards.
        limit = W - 240 if kind == "caption" else W - 150
        _put(im, label(text, **STYLE[kind], limit=limit), y * H, alpha, scale)
    return im


def track(folder, seconds, fps, captions=(), titles=(), ends=()):
    """A numbered picture for every frame; repeated ones are links. Returns how many different pictures were painted."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for f in folder.glob("*.png"):
        f.unlink()
    seen = {}
    for i in range(round(seconds * fps)):
        s = state(i / fps + 1e-6, captions, titles, ends)
        p = folder / f"{i + 1:05d}.png"
        if s not in seen:
            paint(s).save(p, compress_level=1)
            seen[s] = p
        else:
            os.link(seen[s], p)
    return len(seen)


def joined(text="ప్రయాణం"):
    """True when conjuncts really join: the shaped word is clearly narrower than its letters set one by one."""
    return ready() and width(text) < 0.93 * sum(width(c) for c in text) and not np.isnan(width(text))
