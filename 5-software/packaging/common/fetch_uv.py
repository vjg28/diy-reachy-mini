"""Download a pinned uv release binary, check its SHA-256, and unpack it.

    python packaging/common/fetch_uv.py aarch64-apple-darwin      # prints the path of `uv`
    python packaging/common/fetch_uv.py x86_64-pc-windows-msvc     # prints the path of `uv.exe`

Downloads land in `packaging/.cache/uv/<version>/<target>/` (gitignored) and are reused. The
checksums below were copied from the release's own `.sha256` files when the pin was set; a
download that does not match them is deleted and the build stops. To move to a newer uv, change
UV_VERSION and paste the new release's checksums.
"""

from __future__ import annotations

import hashlib
import io
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

UV_VERSION = "0.13.9"
SHA256 = {
    "uv-aarch64-apple-darwin.tar.gz": "5aeca67f2283f75235de40d0bd9c0a5bbc5fce23b6d48b3bf9fa1b2db08382ca",
    "uv-x86_64-apple-darwin.tar.gz": "617a3211261b0fc739562f0071aa34e9739797c510208ede8e2977c30903d041",
    "uv-x86_64-pc-windows-msvc.zip": "edd61f7f5728a56cc62455386661860bdfc7bab65872f39b0c25bdcc1d8e1beb",
    "uv-aarch64-pc-windows-msvc.zip": "72eed595983a4d7d22d79f21065b0f4479cc7e5c7a89104bb410c8f47559a878",
}
CACHE = Path(__file__).resolve().parents[1] / ".cache" / "uv" / UV_VERSION


def fetch(target: str) -> Path:
    windows = "windows" in target
    asset = f"uv-{target}.{'zip' if windows else 'tar.gz'}"
    if asset not in SHA256:
        raise SystemExit(f"no pinned checksum for {asset}; known: {', '.join(SHA256)}")
    out = CACHE / target
    exe = out / ("uv.exe" if windows else "uv")
    if exe.exists():
        return exe
    url = f"https://github.com/astral-sh/uv/releases/download/{UV_VERSION}/{asset}"
    print(f"downloading {url}", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=120) as r:
        data = r.read()
    got = hashlib.sha256(data).hexdigest()
    if got != SHA256[asset]:
        raise SystemExit(f"checksum mismatch for {asset}: got {got}, expected {SHA256[asset]}")
    out.mkdir(parents=True, exist_ok=True)
    (out / asset).write_bytes(data)  # kept, so the checked file can be inspected later
    names = ("uv.exe", "uvx.exe") if windows else ("uv", "uvx")
    if windows:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for m in z.namelist():
                if Path(m).name in names:
                    (out / Path(m).name).write_bytes(z.read(m))
    else:
        with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as t:
            for m in t.getmembers():
                if m.isfile() and Path(m.name).name in names:
                    with t.extractfile(m) as src, open(out / Path(m.name).name, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    (out / Path(m.name).name).chmod(0o755)
    if not exe.exists():
        raise SystemExit(f"{asset} held no {exe.name}")
    return exe


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(fetch(sys.argv[1]))
