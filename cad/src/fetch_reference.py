"""Downloads Pollen Robotics' Reachy Mini MJCF and meshes into reference/mjcf/ (gitignored).

    python3 src/fetch_reference.py

Every model here reads them: the robot's geometry comes from Pollen's MJCF at the home
pose. Pollen's hardware is CC BY-NC-SA 4.0, so these files, and every part derived from
them, are for non-commercial use under the same licence.
"""

import json
import urllib.request
from pathlib import Path

REPO = "pollen-robotics/reachy_mini"
BRANCH = "main"
MJCF_DIR = "src/reachy_mini/descriptions/reachy_mini/mjcf/"
OUT = Path(__file__).resolve().parents[1] / "reference" / "mjcf"


def main():
    tree = json.load(urllib.request.urlopen(f"https://api.github.com/repos/{REPO}/git/trees/{BRANCH}?recursive=1"))
    files = [t["path"] for t in tree["tree"] if t["type"] == "blob" and t["path"].startswith(MJCF_DIR) and "/collision/" not in t["path"]]
    for path in files:
        rel = path[len(MJCF_DIR) :]
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        # meshes live in Git LFS: media.githubusercontent.com serves their content
        host = "media.githubusercontent.com/media" if rel.endswith(".stl") else "raw.githubusercontent.com"
        urllib.request.urlretrieve(f"https://{host}/{REPO}/{BRANCH}/{path}", dest)
        print("fetched", rel)


if __name__ == "__main__":
    main()
