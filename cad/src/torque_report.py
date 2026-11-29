"""Holding torque each head servo needs, over three head workspaces, for option A (MG90S on
Pollen's geometry) and option B (MG996R, spread anchors, longer rods); then the torque option
A's MG90S needs to turn the body.

    cadgen +0.8.0 run src/torque_report.py

Statics of the Stewart platform (lib/stewart.py): the head's weight, and a 0.5 g head
acceleration in each direction, carried by six two-force rods into the cranks. A pose is
reachable when every crank finds an angle inside Pollen's joint limits.

The body's turn: the 6012ZZ carries the weight, so the yaw servo only accelerates the turning
part. Its moment of inertia about the yaw axis is Pollen's (every body under the yaw_body joint
in its MJCF), on a minimum-jerk move as the SDK's goto, plus the bearing's and the cables' drag.

Option A's own parts change both: the hub, the sound card, the amplifier, the controller board,
their printed bay and shelf and the cables come in (EXTRA_A), and eight MG90S take the place of
eight Dynamixel XL330s, 4.6 g lighter each. Pollen's own board stays counted, to err heavy.
"""

import itertools
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

from lib import stewart as S
from lib.servos import MG90S, MG996R

XL330_MASS = 0.018  # kg: the Dynamixel each MG90S replaces
PRINT_DENSITY = 1.27e-6 * 0.6  # kg/mm3: PETG, walls and infill
# (what, kg or None for a printed part's own volume, x, y, z mm, in the head?)
EXTRA_A = [
    ("USB hub and its three plugs", 0.035, -19.5, -6.0, 186.0, True),
    ("USB sound card", 0.015, -2.0, 7.5, 205.0, True),
    ("PAM8403 amplifier, with its knob", 0.008, -14.0, 41.0, 184.0, True),
    ("hub shelf", None, -18.0, 12.0, 177.0, True),
    ("controller board", 0.015, 6.0, 0.0, 50.0, False),
    ("electronics bay", None, -5.0, 0.0, 50.0, False),
    ("cables", 0.040, 0.0, 0.0, 120.0, False),
]


def extras_a():
    """Option A's additions as point masses: (kg, position mm, in the head?), the servo swap included."""
    import camera as C
    import electronics as E
    import head_drive as H

    printed = {"hub shelf": C.hub_shelf_body().volume, "electronics bay": E.bay_body().volume}
    out = [((m if m is not None else printed[n] * PRINT_DENSITY), np.array([x, y, z]), head) for n, m, x, y, z, head in EXTRA_A]
    swap = MG90S.mass - XL330_MASS
    for leg in S.legs():
        out.append((swap, np.array(tuple(H.servo_location(leg).position)), False))
    out += [(swap, np.array([-21.0, s * 43.0, 215.0]), True) for s in (-1, 1)]  # the antennas'
    return out


def head_a():
    h = S.head()
    add = [(m, p) for m, p, head in extras_a() if head]
    mass = h.mass + sum(m for m, _ in add)
    com = (h.mass * h.com + sum(m * p for m, p in add)) / mass
    return S.Head(mass, com, h.centre)

WORKSPACES = {
    "everyday   (+-5 mm, z -5..10, roll/pitch +-15, yaw +-30)": (5, (-5, 10), 15, 30),
    "expressive (+-10 mm, z -10..15, roll/pitch +-25, yaw +-40)": (10, (-10, 15), 25, 40),
    "full       (+-15 mm, z -15..20, roll/pitch +-35, yaw +-50)": (15, (-15, 20), 35, 50),
}
ACCELS = [np.zeros(3)] + [np.array(v) * 9.81 * 0.5 for v in [(0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]]


def poses(xy, z, rp, yaw, n=5):
    lin = lambda a: np.linspace(-a, a, n) if a else [0.0]  # noqa: E731
    d = np.radians
    yield from itertools.product(lin(xy), lin(xy), np.linspace(*z, n), lin(d(rp)), lin(d(rp)), lin(d(yaw)))


def report(name, legs, head, servo):
    print(f"\n{name}: {servo.name}, stall {servo.stall_torque_6v:.2f} N.m at 6 V; head {head.mass:.3f} kg")
    print(f"  holding the head at home: {np.abs(S.motor_torques(np.zeros(6), legs, head)[0]).max():.3f} N.m")
    for label, args in WORKSPACES.items():
        static, dynamic, total = [], [], 0
        for pose in poses(*args):
            total += 1
            t, _ = S.motor_torques(pose, legs, head)
            if t is None:
                continue
            static.append(np.abs(t).max())
            dynamic.append(max(np.abs(S.motor_torques(pose, legs, head, accel=a)[0]).max() for a in ACCELS))
        static, dynamic = np.array(static), np.array(dynamic)
        pct = lambda v: f"{v:.3f} ({100 * v / servo.stall_torque_6v:.0f}%)"  # noqa: E731
        print(
            f"  {label}: reachable {len(static)}/{total}; static p95 {pct(np.percentile(static, 95))}, "
            f"max {pct(static.max())}; with 0.5 g p95 {pct(np.percentile(dynamic, 95))}"
        )


YAW_DRAG = 0.01  # N.m: the 6012ZZ's shields and grease, and the cable bundle twisting (estimate)
STALL_5V = 0.85  # the MG90S's stall at 5 V, as a share of its 6 V figure


def _quat(q):
    w, x, y, z = q
    return np.array([
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ])


def turning_inertia():
    """(mass kg, Izz kg.m2 about the yaw axis) of everything Pollen's yaw_body joint turns."""
    root = ET.parse(Path(__file__).parent.parent / "reference/mjcf/reachy_mini.xml").getroot()
    total = [0.0, 0.0]

    def frame(el):
        p = np.array([float(v) for v in el.get("pos", "0 0 0").split()])
        return p, (_quat([float(v) for v in el.get("quat").split()]) if el.get("quat") else np.eye(3))

    def walk(body, pos, rot, turning):
        p, r = frame(body)
        pos, rot = pos + rot @ p, rot @ r
        turning = turning or any(j.get("name") == "yaw_body" for j in body.findall("joint"))
        inertial = body.find("inertial")
        if turning and inertial is not None:
            ip, ir = frame(inertial)
            m = float(inertial.get("mass"))
            if inertial.get("fullinertia"):
                a = [float(v) for v in inertial.get("fullinertia").split()]
                inertia = np.array([[a[0], a[3], a[4]], [a[3], a[1], a[5]], [a[4], a[5], a[2]]])
            else:
                inertia = np.diag([float(v) for v in inertial.get("diaginertia").split()])
            rw = rot @ ir
            c = pos + rot @ ip
            total[0] += m
            total[1] += (rw @ inertia @ rw.T)[2, 2] + m * (c[0] ** 2 + c[1] ** 2)
        for child in body.findall("body"):
            walk(child, pos, rot, turning)

    for body in root.find("worldbody").findall("body"):
        walk(body, np.zeros(3), np.eye(3), False)
    return tuple(total)


def report_yaw(servo):
    mass, izz = turning_inertia()
    print(f"\nBody turn, Pollen's turning part: {mass:.2f} kg, Izz {izz * 1e4:.1f} kg.cm2")
    for m, p, _ in extras_a():
        mass += m
        izz += m * (p[0] ** 2 + p[1] ** 2) * 1e-6
    print(f"Body turn: {servo.name}, option A's turning part {mass:.2f} kg, Izz {izz * 1e4:.1f} kg.cm2, drag {YAW_DRAG} N.m")
    for seconds in (0.5, 0.75, 1.0, 1.5):
        alpha = 5.7735 * np.pi / 2 / seconds**2  # minimum-jerk peak acceleration over 90 degrees
        t = izz * alpha + YAW_DRAG
        print(
            f"  90 deg in {seconds:.2f} s: {t:.3f} N.m, {100 * t / servo.stall_torque_6v:.0f}% of stall at 6 V, "
            f"{100 * t / (STALL_5V * servo.stall_torque_6v):.0f}% at 5 V"
        )


if __name__ == "__main__":
    report("Option A", S.legs(), head_a(), MG90S)
    report("Option B", S.legs_b(), S.head_b(), MG996R)
    report_yaw(MG90S)
