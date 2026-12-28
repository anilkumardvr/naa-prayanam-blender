import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from studio.render_engine.encode import assemble


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")
@pytest.mark.parametrize("fade,at", [("cut", 0.5), ("fade_in", 0.25)])
def test_finished_video_keeps_the_colours_of_the_frames(tmp_path, fade, at):
    """A wrong colour matrix once turned the sunset green. Compare what a player shows with the rendered frame."""
    fd = tmp_path / "frames"
    fd.mkdir()
    patches = [(240, 180, 120), (200, 110, 60), (110, 140, 190), (90, 120, 50)]
    im = Image.new("RGB", (216, 384))
    for i, c in enumerate(patches):
        im.paste(c, (0, i * 96, 216, i * 96 + 96))
    for f in range(1, 25):
        im.save(fd / f"{f:05d}.png")
    ep = {"video": {"fps": 24}, "shots": [{"id": "a", "duration": 1.0, "transition": fade}]}
    v = assemble(ep, fd, tmp_path / "o.mp4", width=216, height=384)
    subprocess.run(["ffmpeg", "-v", "error", "-ss", str(at), "-i", str(v), "-frames:v", "1", "-vf", "scale=in_color_matrix=bt709:in_range=tv,format=rgb24", str(tmp_path / "x.png")], check=True)
    a = np.asarray(Image.open(tmp_path / "x.png"), float)
    for i, c in enumerate(patches):
        got = a[i * 96 + 48, 108]
        if fade == "fade_in":  # half faded: the hue must be the same, only darker
            assert np.abs(got / got.max() - np.array(c) / max(c)).max() < 0.12, (c, got)
            continue
        assert abs((got[1] - got[0]) - (c[1] - c[0])) < 16 and abs((got[2] - got[1]) - (c[2] - c[1])) < 16, (c, got)
        assert abs(got.mean() - np.mean(c)) < 26, (c, got)


def test_title_card_is_timed_and_safe(tmp_path):
    from studio.subtitle_engine import ass

    ep = {"video": {"fps": 24}, "shots": [{"id": "a", "duration": 2.0}, {"id": "b", "duration": 3.0, "title_card": {"text": "\u0c28\u0c3e {x}", "at": 0.5}}]}
    cards = ass.titles(ep)
    assert cards[0][2:4] == (2.5, 5.0)
    ass.write(None, tmp_path / "t.ass", cards)
    line = [x for x in (tmp_path / "t.ass").read_text("utf-8").splitlines() if ",Title," in x][-1]
    assert line.startswith("Dialogue: 1,0:00:02.50,0:00:05.00") and "{x}" not in line
