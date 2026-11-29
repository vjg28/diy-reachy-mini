"""The head drive's printed parts, built from a spec: the Stewart plate (deck, a cradle
wall per servo, speaker posts), the speaker tray, and the volumes the crank arms sweep.

Option A (six MG90S, Pollen's geometry) and option B (six MG996R, a bigger body) are two
specs of the same builders (head_drive.py, head_drive_b.py).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import build123d as bd
import numpy as np

from . import stewart as S
from .servos import Servo, ear_holes, frame_location, pocket

UP = (bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN)


@dataclass(frozen=True)
class DriveSpec:
    legs: Callable[[], list[S.Leg]]
    servo: Servo
    case_top: float  # the servo's case top, along the joint axis from Pollen's horn plane
    sweep_r: float  # the arm's reach plus clearance
    sweep_axial: tuple[float, float]  # the arm, ball and rod-end socket along the axis
    deck_z: tuple[float, float]
    deck_r: float
    clear_columns: tuple[tuple[float, float, float], ...]  # (x, y, r) kept clear full height
    speaker: tuple[tuple[float, float], tuple[float, float], tuple[float, float]]  # x, y, z of its body
    speaker_magnet: tuple[float, float] | None = None  # a round speaker's magnet (d, t): a round seat
    speaker_post_r: float = 21.0
    speaker_post_angles: tuple[float, ...] = (90.0, 210.0, 330.0)
    wall_t: float = 6.0
    wall_side: float = 4.0  # wall beyond the servo case, each side
    wall_above: float = 7.0  # wall beyond the upper ear tip
    ear_pilot: float = 1.8
    coupler_screw_r: float = 12.0
    coupler_screw_angles: tuple[float, ...] = (90.0, 210.0, 330.0)
    coupler_clear_d: float = 3.4  # through the deck (M3)
    coupler_head_d: float = 6.0  # the head's recess in the deck's top
    coupler_head_depth: float = 2.0
    cable_slots: tuple[tuple[float, float], ...] = ((30.0, 60.0), (150.0, 60.0), (270.0, 60.0))
    cable_slot_r: tuple[float, float] = (18.0, 33.0)


SPEAKER_POST_D = 7.0
SPEAKER_TRAY_T = 3.0
SPEAKER_TRAY_LIP = 8.0  # the tray's wall, above its floor
SPEAKER_CLEAR = 0.6
SPEAKER_WALL = 2.4


def prism(points, z0, height):
    """A straight prism over a polygon, upward from z0 whichever way the points wind."""
    pts = list(points)
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(pts, pts[1:] + pts[:1]))
    if area < 0:
        pts.reverse()
    return bd.Pos(0, 0, z0) * bd.extrude(bd.Polygon(*pts, align=None), amount=height)


def arm_location(leg: S.Leg, theta: float = 0.0) -> bd.Location:
    """A crank arm's frame: on the shaft axis in Pollen's horn plane, +Z out along the
    shaft, +X toward the ball at crank angle theta."""
    e2 = np.cross(leg.axis, leg.e1)
    x = np.cos(theta) * leg.e1 + np.sin(theta) * e2
    return frame_location(leg.anchor, leg.axis, x)


def servo_location(spec: DriveSpec, leg: S.Leg) -> bd.Location:
    """A head servo: its shaft on the joint axis, its case hanging down."""
    return frame_location(leg.anchor + spec.case_top * leg.axis, leg.axis, (0.0, 0.0, -1.0))


def sweep(spec: DriveSpec, leg: S.Leg):
    """The volume a leg's arm, ball and rod-end socket pass through over its range."""
    lo, hi = (np.degrees(v) for v in leg.limits)
    lo, hi = lo - 8.0, hi + 8.0
    a0, a1 = spec.sweep_axial
    profile = bd.Pos(0, 0, a0) * (bd.Plane.XZ * bd.Rectangle(spec.sweep_r, a1 - a0, align=(bd.Align.MIN, bd.Align.MIN)))
    swept = bd.revolve(profile, bd.Axis.Z, revolution_arc=hi - lo)
    return arm_location(leg) * (bd.Rot(0, 0, lo) * swept)


def _cradle(spec: DriveSpec, leg: S.Leg):
    """A wall across the shaft axis that the servo's ears screw to, standing on the deck."""
    loc = servo_location(spec, leg)
    s = spec.servo
    ear_plane = -(s.tab_drop + s.tab_t)
    top_x = s.centre_x - s.tab_span / 2 - spec.wall_above
    shaft_z = float(leg.anchor[2])
    deck_x = shaft_z - spec.deck_z[1] + 0.5  # servo +X is world down: reach the deck
    half_y = s.width / 2 + spec.wall_side
    wall = bd.Pos((top_x + deck_x) / 2, 0, ear_plane - spec.wall_t / 2) * bd.Box(deck_x - top_x, 2 * half_y, spec.wall_t)
    return loc * wall


def _cradle_cuts(spec: DriveSpec, leg: S.Leg):
    s = spec.servo
    return servo_location(spec, leg) * (
        pocket(s, depth_below=spec.wall_t + 60) + ear_holes(s, depth=spec.wall_t, pilot=spec.ear_pilot)
    )


def speaker_posts(spec: DriveSpec):
    """Posts under the speaker, between the deck's cable slots and inside every sweep."""
    r = spec.speaker_post_r
    return [(r * np.cos(np.radians(a)), r * np.sin(np.radians(a))) for a in spec.speaker_post_angles]


def _tray_floor_bottom(spec: DriveSpec):
    return spec.speaker[2][0] - 0.1 - SPEAKER_TRAY_T


def plate_body(spec: DriveSpec, deck_screws, head_d: float, clear_d: float):
    """The deck, the cradle walls and the speaker posts, cut clear of every arm's sweep;
    `deck_screws` are where the deck is screwed down (head seats on the deck)."""
    legs = spec.legs()
    z0, z1 = spec.deck_z
    body = bd.Pos(0, 0, z0) * bd.Cylinder(spec.deck_r, z1 - z0, align=UP)
    for leg in legs:
        body += _cradle(spec, leg)
    post_top = _tray_floor_bottom(spec)
    for x, y in speaker_posts(spec):
        body += bd.Pos(x, y, z1) * bd.Cylinder(SPEAKER_POST_D / 2, post_top - z1, align=UP)
    for x, y, r in spec.clear_columns:
        body -= bd.Pos(x, y, 0) * bd.Cylinder(r, 800)
    for leg in legs:
        body -= sweep(spec, leg)
    for leg in legs:
        body -= _cradle_cuts(spec, leg)
    for x, y in speaker_posts(spec):
        body -= bd.Pos(x, y, post_top) * bd.Cylinder(1.1, 16)
    for x, y in deck_screws:
        body -= bd.Pos(x, y, z0) * bd.Cylinder(clear_d / 2, 20)
        body -= bd.Pos(x, y, z1) * bd.Cylinder(head_d / 2, 4.0)  # head seat, 2 mm deep
    body -= bd.Pos(0, 0, z0) * bd.Cylinder(3.5, 20)  # the yaw horn's centre screw, from above
    for a in spec.coupler_screw_angles:
        x, y = spec.coupler_screw_r * np.cos(np.radians(a)), spec.coupler_screw_r * np.sin(np.radians(a))
        body -= bd.Pos(x, y, z0) * bd.Cylinder(spec.coupler_clear_d / 2, 20)
        body -= bd.Pos(x, y, z1) * bd.Cylinder(spec.coupler_head_d / 2, 2 * spec.coupler_head_depth)  # head seat
    r0, r1 = spec.cable_slot_r
    for centre, width in spec.cable_slots:
        ring = bd.Cylinder(r1, 20) - bd.Cylinder(r0, 20)
        wedge = prism(
            [(0, 0)] + [(90 * np.cos(np.radians(centre + d)), 90 * np.sin(np.radians(centre + d))) for d in np.linspace(-width / 2, width / 2, 9)],
            -10, 20,
        )
        body -= bd.Pos(0, 0, z0) * (ring & wedge)
    return body


def speaker_tray_body(spec: DriveSpec):
    """Carries the speaker from below (the job Pollen's tricap did): Pollen's square one in a
    square pocket, or a round one by its magnet when the spec gives `speaker_magnet`."""
    (x0, x1), (y0, y1), (z_bottom, _) = spec.speaker
    c, w = SPEAKER_CLEAR, SPEAKER_WALL
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    floor_top = z_bottom - 0.1
    z0 = floor_top - SPEAKER_TRAY_T
    if spec.speaker_magnet is None:
        tray = bd.Pos(cx, cy, z0) * bd.Box(x1 - x0 + 2 * (c + w), y1 - y0 + 2 * (c + w), SPEAKER_TRAY_T + SPEAKER_TRAY_LIP, align=UP)
        tray -= bd.Pos(cx, cy, floor_top) * bd.Box(x1 - x0 + 2 * c, y1 - y0 + 2 * c, 40, align=UP)
        tray -= bd.Pos(cx, cy, z0 - 1) * bd.Box(x1 - x0 - 12, y1 - y0 - 12, 40, align=UP)  # its back vents
        # zip-tie slots through the lip, either side, to strap the speaker down
        for y in (y0 - c - w / 2, y1 + c + w / 2):
            for x in (cx - 12, cx + 12):
                tray -= bd.Pos(x, y, floor_top + 2.5) * bd.Box(4.0, w + 2, 2.0)
    else:
        # a round speaker's magnet sits in a ring as deep as the magnet, on the old floor (its
        # screws into the bay's walls unchanged); a zip tie each side, through the ring, up a
        # groove beside the magnet and over the basket's spoke, holds it down
        md, mt = spec.speaker_magnet
        r_in = md / 2 + c
        tray = bd.Pos(cx, cy, z0) * bd.Box(x1 - x0 + 2 * (c + w), y1 - y0 + 2 * (c + w), SPEAKER_TRAY_T, align=UP)
        tray += bd.Pos(cx, cy, floor_top) * bd.Cylinder(r_in + w, mt, align=UP)
        tray -= bd.Pos(cx, cy, floor_top) * bd.Cylinder(r_in, 40, align=UP)
        tray -= bd.Pos(cx, cy, z0 - 1) * bd.Cylinder(md / 2 - 6, 40, align=UP)  # its back vent
        for a in (0.0, 180.0):
            for t in (-6.0, 6.0):
                place = bd.Location((cx, cy, 0), (0, 0, a))
                tray -= place * bd.Pos(r_in + w / 2, t, floor_top + 2.5) * bd.Box(w + 2, 4.0, 2.0)
                tray -= place * bd.Pos(r_in, t, floor_top + 1.5) * bd.Box(2.6, 4.0, 40, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))
    for x, y in speaker_posts(spec):
        tray -= bd.Pos(x, y, z0 - 1) * bd.Cylinder(1.4, 40, align=UP)  # M2.5
    for leg in spec.legs():
        tray -= sweep(spec, leg)
    return tray
