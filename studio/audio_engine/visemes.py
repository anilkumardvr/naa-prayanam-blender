"""Telugu text + character timings -> viseme cues.

Telugu script is close to phonetic, so mapping graphemes works far better than for English. Limits: schwa-like
reductions, fast speech and English loan words are approximations. Always review lip sync by eye.
"""
from __future__ import annotations

VOWELS = {
    "vis_aa": "అఆాఐైఔౌ", "vis_ee": "ఇఈఎఏిీెేఋృ", "vis_oh": "ఒఓొో", "vis_oo": "ఉఊుూ",
}
CONS = {
    "vis_mm": "మపఫబభ", "vis_ff": "వ", "vis_ee": "యసశషచఛజఝ", "vis_oh": "", "vis_oo": "",
}
LATIN = {**dict.fromkeys("aáà", "vis_aa"), **dict.fromkeys("eiy", "vis_ee"), "o": "vis_oh", **dict.fromkeys("uw", "vis_oo"),
         **dict.fromkeys("mpb", "vis_mm"), **dict.fromkeys("fv", "vis_ff")}
VIRAMA, ANUSVARA = "్", "ం"
_V = {c: k for k, s in VOWELS.items() for c in s}
_C = {c: k for k, s in CONS.items() for c in s}
SIGNS = set("ాిీుూృెేైొోౌ")


def is_consonant(c):
    return "క" <= c <= "హ"


def cues(chars, starts, ends, offset=0.0):
    """[(start, end, viseme, strength)] merged and in order."""
    out, tag = [], 0
    n = len(chars)
    for i, c in enumerate(chars):
        if c == "[":
            tag += 1
        if tag:  # delivery tags such as [softly] are not spoken
            tag -= c == "]"
            continue
        a, b = float(starts[i]) + offset, float(ends[i]) + offset
        nxt = chars[i + 1] if i + 1 < n else ""
        c = c.lower()
        if c in _V:
            out.append((a, b, _V[c], 0.95))
        elif c == ANUSVARA:
            out.append((a, b, "vis_mm", 0.8 if not is_consonant(nxt) or nxt in CONS["vis_mm"] else 0.25))
        elif is_consonant(c):
            inherent = nxt not in SIGNS and nxt != VIRAMA  # every bare consonant carries the vowel 'a'
            m = a + (b - a) * (0.45 if inherent else 1.0)
            if c in _C:
                out.append((a, m, _C[c], 0.95 if _C[c] == "vis_mm" else 0.55))
            if inherent:
                out.append((m, b, "vis_aa", 0.62))
        elif c in LATIN:
            out.append((a, b, LATIN[c], 0.8))
    merged = []
    for q in out:
        if q[1] - q[0] < 0.004:
            continue
        if merged and merged[-1][2] == q[2] and q[0] - merged[-1][1] < 0.04:
            p = merged[-1]
            merged[-1] = (p[0], q[1], p[2], max(p[3], q[3]))
        else:
            merged.append(q)
    return merged
