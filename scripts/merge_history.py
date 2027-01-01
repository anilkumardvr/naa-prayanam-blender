"""python scripts/merge_history.py OLD NEW TARGET: puts the entries that changed between OLD and NEW into TARGET."""
import json
import sys
from pathlib import Path


def merge(old, new, target):
    return target | {k: v for k, v in new.items() if old.get(k) != v}


if __name__ == "__main__":
    old, new, target = (json.loads(Path(p).read_text("utf-8")) if Path(p).exists() else {} for p in sys.argv[1:])
    Path(sys.argv[3]).write_text(json.dumps(merge(old, new, target), indent=2, sort_keys=True), "utf-8")
