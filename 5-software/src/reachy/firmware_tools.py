"""Board-side settings written from the laptop (MicroPython files next to main.py)."""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from . import kinematics as K
from .behaviors import SLEEP, SLEEP_ANTENNAS
from .calibration import Calibration


def sleep_pulses(cal: Calibration | None = None) -> list[int]:
    """The nine pulses of the calibrated sleep pose (what the board should boot into)."""
    cal = cal or Calibration.load()
    trim_inv = np.linalg.inv(cal.trim_matrix())
    r = K.ik(trim_inv @ K.create_head_pose(**SLEEP), 0.0)
    if not r.ok:
        raise RuntimeError(f"sleep pose not reachable: {r.reason}")
    return [int(v) for v in cal.pulses(r.joints, 0.0, SLEEP_ANTENNAS)]


def write_boot_pose(port: str | None = None, run=subprocess.run) -> list[int]:
    """Copy /boot.json (the sleep pulses) onto the board with mpremote.

    The board must be idle: unplug and re-plug its USB first (once the laptop has sent it a
    command, its watchdog is armed and interrupting the loop resets it). Servo power OFF.
    """
    us = sleep_pulses()
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "boot.json"
        f.write_text(json.dumps(us))
        cmd = ["mpremote"] + (["connect", port] if port else []) + ["cp", str(f), ":boot.json"]
        run(cmd, check=True)
    return us
