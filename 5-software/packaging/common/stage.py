"""Stage what both desktop apps carry: the `reachy` wheel, pinned requirements, defaults.

    python packaging/common/stage.py OUT_DIR [--calibration FILE]

OUT_DIR/ gets:
    reachy_mini_software-<version>-py3-none-any.whl   the package, built from this working tree
    requirements.txt      every dependency of the app's extras, pinned and hashed from uv.lock
    calibration.default.json   copied to ~/.reachy/calibration.json on first launch if none is there
    firmware/             the RP2040 firmware (for reference and re-flashing; no .uf2)
    micvol.swift, micvol.tag   the mic-volume helper's source and the cache tag `reachy.audio` looks for
    build-id              a hash of all of the above: the launchers reinstall when it changes
    version               the package version
    python-version        the Python the launchers create the venv with

Runs with any Python 3.10+ and needs `uv` on PATH (or $UV).
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXTRAS = ("dashboard", "moves", "vision", "voice")
PYTHON = "3.13"  # the Python the apps install (uv downloads it): the version the robot is tested on


def micvol_source() -> str:
    """`reachy.audio._MICVOL_SWIFT`, read without importing the package (no numpy needed)."""
    tree = ast.parse((ROOT / "src" / "reachy" / "audio.py").read_text(encoding="utf-8"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "_MICVOL_SWIFT" for t in node.targets):
            return ast.literal_eval(node.value)
    raise SystemExit("src/reachy/audio.py has no _MICVOL_SWIFT")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--calibration", type=Path, default=ROOT / "calibration.json",
                    help="the default calibration to ship (default: the repo's calibration.json)")
    a = ap.parse_args()
    uv = os.environ.get("UV") or shutil.which("uv") or "uv"
    out: Path = a.out.resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    subprocess.run([uv, "build", "--wheel", "--out-dir", str(out), str(ROOT)], check=True)
    wheels = list(out.glob("*.whl"))
    if len(wheels) != 1:
        raise SystemExit(f"expected one wheel, got {wheels}")

    cmd = [uv, "export", "--project", str(ROOT), "--frozen", "--no-emit-project", "--no-dev",
           "--format", "requirements-txt", "--output-file", str(out / "requirements.txt")]
    for e in EXTRAS:
        cmd += ["--extra", e]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL)
    req = out / "requirements.txt"  # drop uv's header: it names this machine's paths
    req.write_text("".join(l for l in req.read_text(encoding="utf-8").splitlines(True)
                           if not l.startswith("#")), encoding="utf-8")

    if not a.calibration.exists():
        raise SystemExit(f"no calibration at {a.calibration}")
    shutil.copy2(a.calibration, out / "calibration.default.json")
    shutil.copytree(ROOT / "firmware", out / "firmware",
                    ignore=shutil.ignore_patterns("*.uf2", "__pycache__", ".DS_Store"))

    src = micvol_source()
    (out / "micvol.swift").write_text(src, encoding="utf-8")
    (out / "micvol.tag").write_text(hashlib.sha1(src.encode()).hexdigest()[:10], encoding="ascii")

    (out / "python-version").write_text(PYTHON, encoding="ascii")
    version = wheels[0].name.split("-")[1]
    (out / "version").write_text(version, encoding="ascii")
    h = hashlib.sha256()
    for p in sorted(out.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(out).as_posix().encode())
            h.update(p.read_bytes())
    (out / "build-id").write_text(f"{version}-{h.hexdigest()[:16]}", encoding="ascii")
    print(out)


if __name__ == "__main__":
    main()
