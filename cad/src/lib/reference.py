"""Pollen's Reachy Mini, read from its MJCF at the home pose (every joint at 0).

The upstream robot (CC BY-NC-SA 4.0) is described by the MJCF that onshape-to-robot
exported from Pollen's Onshape assembly; `fetch_reference.py` downloads it into
`reference/mjcf/`. This module walks its body tree and returns, in the world frame and
in millimetres:

- every visual mesh and where it sits (`geoms()`),
- every joint's anchor and axis (`joints()`): the motor shafts the new servos replace,
- every site (`sites()`): the Stewart closing points where rods meet the head.

Plain numpy, no CAD kernel: the analysis scripts and the models both read it.
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MJCF = ROOT / "reference" / "mjcf" / "reachy_mini.xml"
ASSETS = MJCF.parent / "assets"


def quat_to_matrix(q) -> np.ndarray:
    w, x, y, z = (float(v) for v in q)
    n = np.sqrt(w * w + x * x + y * y + z * z)
    w, x, y, z = w / n, x / n, y / n, z / n
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def _frame(el) -> np.ndarray:
    t = np.eye(4)
    t[:3, :3] = quat_to_matrix(el.get("quat", "1 0 0 0").split())
    t[:3, 3] = [float(v) * 1000.0 for v in el.get("pos", "0 0 0").split()]
    return t


@dataclass(frozen=True)
class Geom:
    mesh: str
    body: str
    world: np.ndarray  # 4x4, mm: mesh file coordinates (scaled to mm) -> world


@dataclass(frozen=True)
class Joint:
    name: str
    body: str
    anchor: np.ndarray  # mm
    axis: np.ndarray  # unit
    range_rad: tuple[float, float]


@dataclass(frozen=True)
class Body:
    name: str
    parent: str | None
    world: np.ndarray
    mass_kg: float
    com: np.ndarray  # world, mm


@lru_cache(maxsize=1)
def _walk():
    root = ET.parse(MJCF).getroot()
    bodies: dict[str, Body] = {}
    geoms: list[Geom] = []
    joints: dict[str, Joint] = {}
    sites: dict[str, np.ndarray] = {}

    def visit(el, parent_world, parent_name):
        world = parent_world @ _frame(el)
        name = el.get("name")
        inertial = el.find("inertial")
        mass = float(inertial.get("mass")) if inertial is not None else 0.0
        com_local = (
            np.array([float(v) * 1000 for v in inertial.get("pos").split()] + [1.0])
            if inertial is not None
            else np.array([0, 0, 0, 1.0])
        )
        bodies[name] = Body(name, parent_name, world, mass, (world @ com_local)[:3])
        for child in el:
            if child.tag == "geom" and child.get("mesh"):
                geoms.append(Geom(child.get("mesh"), name, world @ _frame(child)))
            elif child.tag == "joint":
                f = world @ _frame(child)
                axis = world[:3, :3] @ np.array([float(v) for v in child.get("axis", "0 0 1").split()])
                lo, hi = (float(v) for v in child.get("range", "0 0").split())
                joints[child.get("name")] = Joint(child.get("name"), name, f[:3, 3], axis / np.linalg.norm(axis), (lo, hi))
            elif child.tag == "site":
                sites[child.get("name")] = (world @ _frame(child))[:3, 3]
            elif child.tag == "body":
                visit(child, world, name)

    for top in root.find("worldbody").findall("body"):
        visit(top, np.eye(4), None)
    return bodies, geoms, joints, sites


def bodies() -> dict[str, Body]:
    return _walk()[0]


def geoms() -> list[Geom]:
    return _walk()[1]


def joints() -> dict[str, Joint]:
    return _walk()[2]


def sites() -> dict[str, np.ndarray]:
    return _walk()[3]


def geom(mesh: str, index: int = 0) -> Geom:
    found = [g for g in geoms() if g.mesh == mesh]
    if not found:
        raise KeyError(mesh)
    return found[index]


def mesh_path(mesh: str) -> Path:
    return ASSETS / f"{mesh}.stl"


def subtree(name: str) -> list[str]:
    """The body and every body below it."""
    out, todo = [], [name]
    by_parent: dict[str | None, list[str]] = {}
    for b in bodies().values():
        by_parent.setdefault(b.parent, []).append(b.name)
    while todo:
        n = todo.pop()
        out.append(n)
        todo.extend(by_parent.get(n, []))
    return out
