"""Build the full set and render one draft frame per shot. Proves Blender works on this machine."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio.paths import REPO  # noqa: E402
from studio.render_engine.render import render_frames  # noqa: E402
from studio.storyboard_engine.loader import load, timeline  # noqa: E402

ep = load(REPO / "examples/episodes/demo_kite.yaml", public=True)
want = [f + n // 2 for _, f, n in timeline(ep)]
with tempfile.TemporaryDirectory() as d:
    print(render_frames(ep, "draft", d, frames=want))
    import numpy as np
    from PIL import Image

    for f in want:
        a = np.asarray(Image.open(Path(d) / "frames" / f"{f:05d}.png"), float)
        assert a.std() > 20 and 40 < a.mean() < 230, f"frame {f} looks empty or badly exposed"
print("Blender render: ok")
