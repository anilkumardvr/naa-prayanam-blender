"""Layered drawing for shots whose camera stands still: one full drawing, then only the part of each picture that moves.

`limited`      conversations, faces, held moments. Characters are drawn 12 times a second ("on twos").
`environment`  places and memories. The same, with a longer camera move.
The camera move itself is added afterwards at the full frame rate, so the picture never freezes.
"""
from __future__ import annotations

import cv2
import numpy as np

HOLD = 2          # output frames per drawing
LOW = 0.20        # size of the scouting pictures that find what moves
FEATHER = 14      # soft edge of the moving area, in pixels at 1080 wide
MOVES = {"limited": (1.0, 1.045), "environment": (1.0, 1.085)}


def changed(plate, picture, threshold=11):
    """Mask of everything that differs from the first drawing."""
    m = (cv2.absdiff(plate, picture).max(-1) > threshold).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))


def boxes(masks, margin=0.022, start_cost=0.055):
    """Few, tight rectangles (x0, y0, x1, y1 in 0-1, top-left origin) round all that moves.

    Every extra rectangle costs about as much as drawing 5% of the picture, so near ones are joined."""
    m = np.maximum.reduce(list(masks))
    h, w = m.shape
    d = max(1, round(margin * w))
    n, _, st, _ = cv2.connectedComponentsWithStats(cv2.dilate(m, np.ones((2 * d + 1, 2 * d + 1), np.uint8)))
    B = [(x / w, y / h, (x + a) / w, (y + b) / h) for x, y, a, b, _ in st[1:n]]
    size = lambda r: (r[2] - r[0]) * (r[3] - r[1])
    join = lambda p, q: (min(p[0], q[0]), min(p[1], q[1]), max(p[2], q[2]), max(p[3], q[3]))
    while len(B) > 1:
        gain, i, j = max((size(B[i]) + size(B[j]) + start_cost - size(join(B[i], B[j])), i, j) for i in range(len(B)) for j in range(i))
        if gain <= 0:
            break
        q = join(B[i], B[j])
        B = [b for k, b in enumerate(B) if k not in (i, j)] + [q]
    return B


def paste(plate, part, box):
    """Lay the freshly drawn area over the background, softly at its edges (hard where it touches the frame edge)."""
    H, W = plate.shape[:2]
    h, w = part.shape[:2]
    x0, y0 = int(round(box[0] * W)), int(round(box[1] * H))
    x0, y0 = min(x0, W - w), min(y0, H - h)
    f = max(2, int(FEATHER * W / 1080))
    ramp = lambda n, a, b: np.minimum(np.where(a, np.clip((np.arange(n) + 1) / f, 0, 1), 1.0), np.where(b, np.clip((n - np.arange(n)) / f, 0, 1), 1.0))
    k = (ramp(h, y0 > 0, y0 + h < H)[:, None] * ramp(w, x0 > 0, x0 + w < W)[None]).astype(np.float32)
    k = cv2.merge([k] * 3)
    out = plate.copy()
    under = out[y0:y0 + h, x0:x0 + w]
    out[y0:y0 + h, x0:x0 + w] = cv2.convertScaleAbs(cv2.add(cv2.multiply(part.astype(np.float32), k), cv2.multiply(under.astype(np.float32), 1 - k)))
    return out


def move(picture, technique, t, dur, seed=0, focus=(0.5, 0.42)):
    """Slow push-in towards the faces with a trace of handheld drift. Alternates direction between shots."""
    from ..animation_engine.clips import drift, ease

    a, b = MOVES[technique]
    if seed % 2:
        a, b = b, a
    u = ease(t, 0, dur) * 0.6 + 0.4 * t / dur
    H, W = picture.shape[:2]
    z = a + (b - a) * u + 0.006
    fx, fy = focus[0] * W, focus[1] * H
    room = (z - 1) * W * 0.4
    dx, dy = min(2.2 * W / 1080, room) * drift(t, 71 + seed, 0.2), min(2.2 * W / 1080, room) * drift(t, 73 + seed, 0.23)
    M = np.array([[z, 0, fx * (1 - z) + dx], [0, z, fy * (1 - z) + dy]])
    return cv2.warpAffine(picture, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def enlarge(picture, W, H):
    if picture.shape[1] == W:
        return picture
    big = cv2.resize(picture, (W, H), interpolation=cv2.INTER_LANCZOS4)
    return cv2.addWeighted(big, 1.28, cv2.GaussianBlur(big, (0, 0), 1.1 * W / 1080), -0.28, 0)


def drawing_of(i, n, speech_fps=HOLD):
    """Which drawing an output frame shows (0-based within the shot)."""
    return min(i - i % speech_fps, n - 1)


def even_split(costs, parts):
    """Cut a list of costs into `parts` runs of neighbours of about equal total. Returns [(start, end)]."""
    c = np.concatenate([[0], np.cumsum(costs)])
    cut = [int(np.searchsorted(c, c[-1] * i / parts)) for i in range(parts)] + [len(costs)]
    return [(min(a, b), b) for a, b in zip(cut, cut[1:])]
