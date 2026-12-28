# Setup

## Mac

```bash
brew install python@3.13 ffmpeg
git clone https://github.com/anilkumardvr/naa-prayanam-blender && cd naa-prayanam-blender
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt pytest ruff
python scripts/smoke_render.py
```

This installs Blender 5.2 LTS as a Python module. The Blender app is optional: install the same version from blender.org to open the files that `studio blend` saves. A Mac has not been tested yet; the smoke render above is the check.

## Private folder

Real stories live outside the repository, by default in `~/naa-prayanam-private`. Change it with `NP_PRIVATE_DIR`. The studio refuses a private folder inside the repository.

```text
naa-prayanam-private/
  memories/      your own words
  episodes/      storyboards (ep_001.yaml, ...)
  characters/    designs based on real people
  metadata/      titles, descriptions, captions
  audio_cache/   generated audio and the credit log
  build/         frames and videos
```

## GitHub Actions

| Workflow | Runs | Purpose |
|---|---|---|
| CI | every push | lint, secrets, licences, tests, three real Blender frames |
| Render preview | by hand | fictional demo only |
| Render approved episode | by hand, owner only | private episode; needs the vault |
| Publish approved episode | by hand, owner only | needs your approval |

Before using the last two, in **Settings → Environments** create `rendering` and `publication`, add yourself as a required reviewer, and store the secrets there. See [Credentials](credentials.md).

GitHub's terms limit Actions to work related to the repository's software project. Rendering previews to test this engine fits that. If daily episode rendering becomes the main use, move it to your own machine as a self-hosted runner. For a public repository, only ever use a self-hosted runner that is offline except while you render, and keep "Require approval for all external contributors" on.
