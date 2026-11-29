"""Joint angles <-> servo pulses, from `calibration.json`.

The file (repo root, or $REACHY_CALIBRATION) holds what the bench measured:
- `home_us_by_gp`: the pulse that puts each Stewart arm level (joint 0).
- `lower_tip_sign_by_gp`: +1 when more microseconds LOWER that arm's tip.
- optional `yaw_home_us`, `yaw_sign`, `antenna_home_us` [right, left], `antenna_sign` [right, left],
  `us_per_deg` (default 11.1: MG90S / MG996R, 2000 us over 180 deg).
- `rod_mm`: the six rods' length, ball centre to ball centre (Pollen's: 85). All motion is
  computed from it, so measure your rods and put the number here.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import kinematics as K
from .kinematics import ARM_W

N_CHANNELS = 9
YAW_CH, ANT_R_CH, ANT_L_CH = 6, 7, 8
PULSE_MIN, PULSE_MAX = 600, 2400
# +1 when a positive joint angle raises the arm's tip (stewart_1..6).
TIP_UP_SIGN = np.sign(ARM_W[:, 2]).astype(int)


def default_path() -> Path:
    env = os.environ.get("REACHY_CALIBRATION")
    if env:
        return Path(env)
    return Path(__file__).resolve().parents[2] / "calibration.json"


@dataclass
class Calibration:
    home_us: list[int] = field(default_factory=lambda: [1500] * 6)  # by GP0..5
    lower_sign: list[int] = field(default_factory=lambda: [1] * 6)  # by GP0..5
    channel_of_arm: list[int] = field(default_factory=lambda: [5, 4, 3, 2, 1, 0])  # stewart_k -> GP
    yaw_home_us: int = 1500
    yaw_sign: int = 1
    antenna_home_us: tuple[int, int] = (1500, 1500)
    antenna_sign: tuple[int, int] = (1, -1)
    us_per_deg: float = 11.1
    rod_mm: float = K.DEFAULT_ROD_MM
    # Where the head REALLY sits when level arms are commanded (mm, deg, relative to the CAD's
    # neutral): x, y, z, roll, pitch, yaw. The robot commands the inverse so the real head lands
    # where it is asked to. Measured from head-to-body gaps and photos (`reachy calibrate`).
    head_trim: tuple = (0.0, 0.0, 0.0, 0.0, 0.0, 0.0)
    # Model gap minus real gap (collision.py). 17 mm until the head trim is measured.
    clearance_offset_mm: float = 17.0
    path: Path | None = None

    @classmethod
    def load(cls, path: Path | str | None = None) -> "Calibration":
        p = Path(path) if path else default_path()
        if not p.exists():
            return cls(path=p)
        d = json.loads(p.read_text())
        cal = cls(path=p)
        if "home_us_by_gp" in d:
            cal.home_us = [int(d["home_us_by_gp"].get(f"GP{i}", 1500)) for i in range(6)]
        if "lower_tip_sign_by_gp" in d:
            cal.lower_sign = [int(d["lower_tip_sign_by_gp"].get(f"GP{i}", 1)) for i in range(6)]
        if "channel_of" in d:
            cal.channel_of_arm = [int(d["channel_of"][f"stewart_{k}"]) for k in range(1, 7)]
        cal.yaw_home_us = int(d.get("yaw_home_us", cal.yaw_home_us))
        cal.yaw_sign = int(d.get("yaw_sign", cal.yaw_sign))
        cal.antenna_home_us = tuple(d.get("antenna_home_us", cal.antenna_home_us))
        cal.antenna_sign = tuple(d.get("antenna_sign", cal.antenna_sign))
        cal.us_per_deg = float(d.get("us_per_deg", cal.us_per_deg))
        cal.rod_mm = float(d.get("rod_mm", cal.rod_mm))
        K.set_rod_length(cal.rod_mm)  # every pose, collision check and move plan follows it
        if "head_trim" in d:
            t = d["head_trim"]
            cal.head_trim = tuple(float(t.get(k, 0.0)) for k in ("x", "y", "z", "roll", "pitch", "yaw"))
        cal.clearance_offset_mm = float(d.get("clearance_offset_mm", cal.clearance_offset_mm))
        return cal

    def trim_matrix(self) -> np.ndarray:
        from .kinematics import create_head_pose

        return create_head_pose(*self.head_trim)

    def save_extra(self, **values) -> None:
        """Write keys into calibration.json, keeping everything else in it."""
        assert self.path is not None
        d = json.loads(self.path.read_text()) if self.path.exists() else {}
        d.update(values)
        self.path.write_text(json.dumps(d, indent=2) + "\n")

    # --- angles -> pulses ---------------------------------------------------------------
    def pulses(self, joints_rad, body_yaw_rad: float, antennas_rad) -> list[int]:
        """Nine pulses (GP0..GP8) for CAD joints stewart_1..6, body yaw and antennas [right, left]."""
        us = [1500] * N_CHANNELS
        k = self.us_per_deg
        for arm, q in enumerate(joints_rad):
            gp = self.channel_of_arm[arm]
            up_deg = np.degrees(q) * TIP_UP_SIGN[arm]
            us[gp] = self.home_us[gp] - self.lower_sign[gp] * up_deg * k
        us[YAW_CH] = self.yaw_home_us + self.yaw_sign * np.degrees(body_yaw_rad) * k
        for i, ch in enumerate((ANT_R_CH, ANT_L_CH)):
            us[ch] = self.antenna_home_us[i] + self.antenna_sign[i] * np.degrees(antennas_rad[i]) * k
        return [int(round(min(PULSE_MAX, max(PULSE_MIN, v)))) for v in us]

    def angles(self, us: list[int]):
        """Inverse of `pulses`: (joints rad, body_yaw rad, antennas rad) from nine pulses."""
        k = self.us_per_deg
        q = np.zeros(6)
        for arm in range(6):
            gp = self.channel_of_arm[arm]
            up_deg = (self.home_us[gp] - us[gp]) / (self.lower_sign[gp] * k)
            q[arm] = np.radians(up_deg * TIP_UP_SIGN[arm])
        yaw = np.radians((us[YAW_CH] - self.yaw_home_us) / (self.yaw_sign * k))
        ant = [np.radians((us[ch] - self.antenna_home_us[i]) / (self.antenna_sign[i] * k)) for i, ch in enumerate((ANT_R_CH, ANT_L_CH))]
        return q, float(yaw), np.array(ant)
