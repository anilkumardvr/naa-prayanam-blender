"""Telugu lettering must be shaped the same on every machine."""
import numpy as np

from studio.subtitle_engine import paint as P


def test_conjuncts_join():
    assert P.joined("ప్రయాణం") and P.joined("అమ్మ") and P.joined("ఉన్నట్టే")


def test_captions_never_leave_the_picture():
    im = P.label("అప్పటివరకు నాకు తెలిసిన ప్రపంచం ఒక్కసారిగా మారిపోయింది అని అనుకున్నాను", **P.CAPTION)
    assert im.width < P.W
    assert P.label("నా ప్రయాణం", **P.TITLE).height < 520  # the title stays on one line


def test_track_has_a_picture_for_every_frame(tmp_path):
    n = P.track(tmp_path, 2.0, 24, captions=[("అమ్మ", 0.5, 1.5)])
    files = sorted(tmp_path.glob("*.png"))
    assert len(files) == 48 and 2 <= n <= 5
    a = lambda i: np.asarray(P.Image.open(files[i]))[..., 3].max()
    assert a(2) == 0 and a(24) == 255 and a(47) == 0


def test_last_words_and_invitation_do_not_overlap():
    s = P.state(3.0, [("రండి", 0, 9)], [], [("ఎలా?", "ఫాలో", 0, 9)])
    y = {k[0]: k[2] for k in s}
    assert abs(y["caption"] - y["sub"]) > 0.08
