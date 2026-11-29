"""Ready-made moves. Each takes a ReachyMini and blocks until done. Gentle by design.

Safety (the servos have no feedback): the head is only ~5 mm clear of the body's top edge at
neutral, so expressive moves happen at AWAKE_Z above it, the BODY does the big turns (the head
follows it), and the head never turns more than ~8 deg relative to the body. The robot also
checks every pose against the shell meshes (collision.py) and lifts or refuses unsafe ones.

Every expressive behaviour (`@awake`) starts from the awake pose: started from sleep (head low,
antennas pointing down), it first comes alive in ~1 s, eased, so a head-only move like `nod`
never plays with the sleep antennas. Only `goto_sleep` and `antennas_sad` point them down.
"""

from __future__ import annotations

import functools
import time

import numpy as np

from .kinematics import create_head_pose

R = np.radians
AWAKE_Z = 0.0  # neutral IS the awake pose: set live (calibration.json home)
SLEEP_ANTENNAS = [R(-160), R(160)]  # pointing down, like Pollen's sleep (antennas re-seated)
SLEEP = dict(z=-17.0, pitch=5.0)  # rest pose the owner set in the app (z -18 was the guard limit); quiet: less servo load, less speaker buzz


def P(x=0.0, y=0.0, z=0.0, roll=0.0, pitch=0.0, yaw=0.0):
    """A head pose relative to the AWAKE pose."""
    return create_head_pose(x, y, z + AWAKE_Z, roll, pitch, yaw)


AWAKE_ANTENNAS = [0.0, 0.0]  # up
DROWSY_ANTENNA_DEG = 60.0  # an antenna further than this from up is not awake (sleep is +-160)
DROWSY_Z = AWAKE_Z - 8.0  # mm: a head lower than this is nearer the sleep pose (z -17) than awake
COME_ALIVE_S = 1.0


def is_drowsy(mini) -> bool:
    """The commanded pose is asleep, or near it: an antenna far from up, or the head down low."""
    ant = np.degrees(mini.get_present_antenna_joint_positions())
    return bool(np.max(np.abs(ant)) > DROWSY_ANTENNA_DEG or mini.get_current_head_pose()[2, 3] < DROWSY_Z)


def come_alive(mini, duration: float = COME_ALIVE_S) -> bool:
    """If drowsy (asleep, or antennas still down), glide to the awake pose first: head to P(), body
    straight, antennas up, eased. Returns whether it moved. Awake already, it does nothing, so a
    move that starts awake keeps its antennas (a drooped antennas_sad stays drooped)."""
    if not is_drowsy(mini):
        return False
    mini.goto_target(head=P(), antennas=AWAKE_ANTENNAS, body_yaw=0.0, duration=duration, method="ease_in_out")
    return True


def awake(fn):
    """A behaviour that plays from the awake pose: it comes alive first when started from sleep,
    so it never inherits the sleep pose's low head and down-pointing antennas."""
    @functools.wraps(fn)
    def run(mini, *args, **kwargs):
        come_alive(mini)
        return fn(mini, *args, **kwargs)
    return run


def turn(mini, deg: float, head_extra: float = 0.0, duration: float = 1.0, **kw) -> None:
    """Body to `deg`, head following it (plus a little extra), so the head never meets the rim."""
    mini.goto_target(head=P(yaw=deg + head_extra, **kw), body_yaw=R(deg), duration=duration, method="ease_in_out")


def neutral(mini, duration: float = 1.0) -> None:
    mini.goto_target(head=P(), antennas=[0, 0], body_yaw=0.0, duration=duration)


def wake_up(mini) -> None:
    """From the sleep pose: rise, perk the antennas, a little wiggle."""
    mini.goto_target(head=create_head_pose(**SLEEP), antennas=SLEEP_ANTENNAS, body_yaw=0.0, duration=1.0)
    mini.goto_target(head=P(), antennas=[0, 0], duration=1.5, method="ease_in_out")
    mini.goto_target(antennas=[R(25), R(-25)], duration=0.4)
    mini.goto_target(antennas=[R(-25), R(25)], duration=0.4)
    mini.goto_target(antennas=[0, 0], duration=0.4)


def goto_sleep(mini) -> None:
    """Body straight, head down to the rest pose (SLEEP), antennas pointing down."""
    mini.goto_target(head=P(), body_yaw=0.0, duration=1.0)
    mini.goto_target(head=create_head_pose(**SLEEP), antennas=SLEEP_ANTENNAS, duration=2.0, method="ease_in_out")


@awake
def nod(mini, times: int = 2, amp_deg: float = 10) -> None:
    for _ in range(times):
        mini.goto_target(head=P(pitch=amp_deg), duration=0.35)
        mini.goto_target(head=P(pitch=-amp_deg / 2), duration=0.35)
    mini.goto_target(head=P(), duration=0.3)


@awake
def shake(mini, times: int = 2, amp_deg: float = 15) -> None:
    for _ in range(times):
        turn(mini, amp_deg, 4, duration=0.4)
        turn(mini, -amp_deg, -4, duration=0.4)
    turn(mini, 0, duration=0.35)


@awake
def tilt(mini, side: int = 1, amp_deg: float = 12, hold: float = 0.6) -> None:
    """Curious head tilt; side +1 = left side up (right ear down)."""
    mini.goto_target(head=P(roll=side * amp_deg, z=2), duration=0.6)
    time.sleep(hold)
    mini.goto_target(head=P(), duration=0.6)


@awake
def look_around(mini, amp_deg: float = 35) -> None:
    for deg in (amp_deg, -amp_deg, 0):
        turn(mini, deg, 6 * np.sign(deg), duration=1.4)
        time.sleep(0.3)


@awake
def antennas_happy(mini, times: int = 3, amp_deg: float = 30) -> None:
    for _ in range(times):
        mini.goto_target(antennas=[R(amp_deg), R(-amp_deg)], duration=0.25)
        mini.goto_target(antennas=[R(-amp_deg), R(amp_deg)], duration=0.25)
    mini.goto_target(antennas=[0, 0], duration=0.3)


@awake
def antennas_sad(mini) -> None:
    mini.goto_target(head=P(pitch=10, z=-3), antennas=[R(-45), R(45)], duration=1.2)


@awake
def breathe(mini, seconds: float = 10.0) -> None:
    """Idle: slow up-down and a slight antenna sway, streamed with set_target."""
    t0 = time.monotonic()
    mini.goto_target(head=P(), duration=0.5)
    while (t := time.monotonic() - t0) < seconds:
        s = np.sin(2 * np.pi * t / 4.0)
        mini.set_target(head=P(z=2.0 * s, pitch=-1.5 * s), antennas=[R(8 * s), R(-8 * s)])
        time.sleep(0.02)
    mini.goto_target(head=P(), antennas=[0, 0], duration=0.5)


@awake
def dance(mini, beats: int = 8, bpm: float = 100) -> None:
    beat = 60.0 / bpm
    for i in range(beats):
        side = 1 if i % 2 else -1
        mini.goto_target(head=P(roll=8 * side, z=3 * (i % 2), yaw=10 * side), antennas=[R(30 * side), R(30 * side)],
                         body_yaw=R(10 * side), duration=beat * 0.9)
    neutral(mini, 0.6)


BEHAVIORS = {
    "wake_up": wake_up, "goto_sleep": goto_sleep, "neutral": neutral, "nod": nod, "shake": shake,
    "tilt": tilt, "look_around": look_around, "antennas_happy": antennas_happy,
    "antennas_sad": antennas_sad, "breathe": breathe, "dance": dance,
}
