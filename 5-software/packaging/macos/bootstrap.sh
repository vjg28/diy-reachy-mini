#!/bin/bash
# Reachy.app's installer, run by the launcher (Reachy.swift) on every launch.
#
# Fast path (already installed, same build): a few file checks, then exit 0.
# Otherwise: Python and a venv with the pinned uv, every dependency from the pinned
# requirements, then the reachy wheel. A newer app (different build-id) reinstalls.
# Lines starting with "STEP " are shown in the app's progress window.
#
# Needs: REACHY_RESOURCES (the app's Resources), REACHY_APP_SUPPORT, REACHY_HOME, HOME.
set -euo pipefail

RES="${REACHY_RESOURCES:?}"
SUP="${REACHY_APP_SUPPORT:?}"
RHOME="${REACHY_HOME:?}"
PAY="$RES/payload"
UV="$RES/uv/uv"
VENV="$SUP/venv"
PY="$(cat "$PAY/python-version")"

export UV_CACHE_DIR="${UV_CACHE_DIR:-$SUP/cache/uv}"  # (a test may share a warm cache)
export UV_PYTHON_INSTALL_DIR="$SUP/python"
export UV_NO_CONFIG=1
export UV_NO_PROGRESS=1
unset VIRTUAL_ENV PYTHONPATH PYTHONHOME CONDA_PREFIX UV_PYTHON UV_SYSTEM_PYTHON UV_INDEX_URL 2>/dev/null || true

step() { echo "STEP $*"; }

want="$(cat "$PAY/build-id")"
have="$(cat "$SUP/installed-build-id" 2>/dev/null || true)"

venv_ok() {
    [[ -x "$VENV/bin/python" ]] &&
        "$VENV/bin/python" -c "import sys; sys.exit(0 if '%d.%d' % sys.version_info[:2] == '$PY' else 1)" 2>/dev/null
}

if [[ "$want" != "$have" || ! -x "$VENV/bin/reachy" ]] || ! venv_ok; then
    mkdir -p "$SUP"
    if [[ -n "$have" && "$want" != "$have" ]]; then
        echo "updating from $have to $want"
    fi
    rm -f "$SUP/installed-build-id"
    if ! venv_ok; then
        step "Setting up Python (first launch only)…"
        rm -rf "$VENV"
        "$UV" venv --python "$PY" --managed-python "$VENV"
    fi
    step "Installing Reachy's software (the first time takes a few minutes)…"
    "$UV" pip sync --python "$VENV/bin/python" "$PAY/requirements.txt"
    step "Installing Reachy…"
    "$UV" pip install --python "$VENV/bin/python" --no-deps --reinstall "$PAY"/*.whl
    step "Checking the installation…"
    "$VENV/bin/python" -c "import reachy.dashboard, reachy.cli, fastapi, uvicorn, cv2, sounddevice, faster_whisper"
    echo "$want" > "$SUP/installed-build-id"
    echo "installed $want"
fi

# Every launch: defaults the owner may not have yet. Never overwrite what is there.
mkdir -p "$RHOME" "$SUP/data/hf"
if [[ -z "${REACHY_CALIBRATION:-}" || "$REACHY_CALIBRATION" == "$RHOME/calibration.json" ]]; then
    if [[ ! -e "$RHOME/calibration.json" ]]; then
        cp "$PAY/calibration.default.json" "$RHOME/calibration.json"
        echo "copied the default calibration to $RHOME/calibration.json"
    fi
fi

# The mic-volume helper, prebuilt (`reachy.audio` would otherwise compile it with swiftc, which
# asks a Mac without developer tools to install them). Same name and folder it looks in.
if [[ -f "$RES/micvol" ]]; then
    cache="${XDG_CACHE_HOME:-$HOME/Library/Caches}/reachy"
    exe="$cache/micvol-$(cat "$PAY/micvol.tag")"
    if [[ ! -x "$exe" ]]; then
        mkdir -p "$cache"
        cp "$RES/micvol" "$exe"
        chmod 755 "$exe"
        echo "installed the mic-volume helper"
    fi
fi
exit 0
