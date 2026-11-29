# How the CAD was made: text-to-cad

Every new part of this robot is Python code. It was written by Claude, working through [text-to-cad](https://github.com/earthtojake/text-to-cad) (`cadgen`, with [build123d](https://github.com/gumyr/build123d) underneath), from plain-language requests. Pollen's own model was read as data, so every part sits on Pollen's real joint axes, and every change was checked against Pollen's meshes before anything was printed.

This page covers the setup, the workflow, real example prompts with the code they produced, the scripts, and how to rebuild. The story around it is in [HOW_IT_WAS_MADE.md](HOW_IT_WAS_MADE.md), and the interactive version is the website's [How it was made](../site/story/index.html) page.


<p align="center">
  <img src="../site/story/img/still_0300.jpg" width="48%" alt="Every new part in orange, inside Pollen's see-through shells">
  <img src="../site/story/img/cad_robot_a.jpg" width="40%" alt="Option A as text-to-cad first rendered it">
</p>

---

## The setup

| What | How it was used |
| --- | --- |
| Python and packages | [uv](https://docs.astral.sh/uv/) (`brew install uv`); cadgen ran through uvx, and `cadgen doctor` checked the install |
| CAD kernel | cadgen 0.8.0 with build123d (OpenCascade) |
| Running a script | `cadgen +0.8.0 run src/<file>.py` from the `cad/` folder; the system Python had no numpy, so everything ran through cadgen |
| Looking at a part | `cadgen +0.8.0 snapshot <part> out.png --camera front --display shaded`, or a camera position as JSON; `--display parts` colours each part |
| Viewing the assembly | the text-to-cad viewer, which also recorded the clips in `media/film/viewer/` |
| Simulation | MuJoCo through `uv run --with mujoco` ([../cad/SIM.md](../cad/SIM.md)) |
| Mesh edits | trimesh, manifold3d and shapely through `uv run --with ...` (Pollen's parts are meshes, not CAD) |

---

## The workflow

```
 ask in plain words
        │
        ▼
 Claude reads Pollen's model, proposes a plan ──► owner: yes / change it
        │                                          (the rule: explain before editing)
        ▼
 a @model function per part (build123d)
        │
        ▼
 check_fit.py: Pollen's meshes, the other new parts, arm sweeps ──► collision? back to the code
        │
        ▼
 snapshot: look at it (shells hidden, sections, the bed)
        │
        ▼
 exports.py / print_a.py: STL, 3MF, STEP, GLB, parts laid flat on plates
        │
        ▼
 print, then measure the real part ──► the measurement goes back into the code
```

Five habits made it work:

1. **Pollen's geometry is data, not a picture.** `fetch_reference.py` downloads Pollen's MJCF and meshes; `lib/reference.py` reads the MJCF at the home pose, in millimetres. The six head joints, the yaw axis, the antenna axes and every shell come from there, so a crank arm is drawn on the exact shaft Pollen's motor turned, and Pollen's inverse kinematics still work.
2. **Pollen's meshes stand in the assembly as solids.** `lib/faceted.py` sews each mesh into a faceted solid, so the fit checks can ask "is this point of Pollen's shell inside our part?".
3. **One function per part, built from a spec.** Option A (MG90S) and option B (MG996R) are two `DriveSpec`s fed to the same builders in `lib/drive.py`. Swapping a servo is a new spec.
4. **Every change re-runs the checks.** "Clean" means `check_fit.py` printed no `COLLISION`, `OVERLAP` or `SWEEP` line. Because it tests mesh points, a snapshot was always taken too.
5. **Measure, then re-cut.** Datasheet sizes are guesses. Each part that arrived was measured, and the code was updated before printing the part that holds it (the foot's back panel, the speaker tray, the camera holder).

---

## Example prompts and the code they produced

The prompts below are paraphrased from the build sessions. The code is from `cad/` as it stands.

### 1. "The connectors to the motors are way too big"

> The connectors joining the motors in option A are way too big compared with the horns that come with the motor.

Claude swept crank lengths against Pollen's poses in code: a crank as short as the stock horn reaches only about a third of the expressive poses. So the arm keeps Pollen's length, and the horn is let into a recess on its back.

```python
# cad/src/head_drive.py
def arm_body(hub_r, arm_back, arm_outer, stud_sink, horn_cut, horn_screws, centre_hole_d):
    """A crank arm in its frame (see drive.arm_location): the stock horn let into its back
    face, an M3 ball stud at the crank radius, its collar sunk, a nut trapped under it."""
    arm = (
        bd.Pos(0, 0, arm_back) * bd.Cylinder(hub_r, arm_outer - arm_back, align=UP)
        + prism([(0, hub_r), (CRANK, TIP_R), (CRANK, -TIP_R), (0, -hub_r)], arm_back, arm_outer - arm_back)
        + bd.Pos(CRANK, 0, arm_back) * bd.Cylinder(TIP_R, arm_outer - arm_back, align=UP)
    )
    arm -= horn_cut
    arm -= bd.Cylinder(centre_hole_d / 2, 40)
    for x, y in horn_screws:
        arm -= bd.Pos(x, y, 0) * bd.Cylinder(HORN_SCREW_D / 2, 40)
    ...

@model
def crank_arm():
    return crank_arm_body()
```

<img src="../site/story/img/cad_crank_arm.jpg" width="420" alt="The crank arm as text-to-cad's snapshot drew it">

### 2. "Find a more affordable bearing, and plan before you edit"

> Bearings shouldn't cost much. Find a more affordable one first, make sure we can go back to the previous version, and give me a plan before you start the edits. We can't compromise on the bearing, but we can make the motor smaller.

Claude compared bearings on Amazon.in in the browser, tagged the old design in git, then rebuilt the base around a 6012ZZ with the yaw servo standing inside its bore. The module's description is the design:

```python
# cad/src/base_a.py
"""Option A's base: a short dark foot tucked under the body, as Pollen's, with an MG90S
turning the body from inside the 6012ZZ's bore.

Nothing else lives in the base. The electronics ride in the turning body, so the foot holds
only the yaw servo, the bearing's static seat and the back panel: USB-C to the laptop, the
5 V DC jack and the power switch. ...

The cables cross from the foot to the turning body inside the bearing's bore, in the ring
between the coupler and the sleeve: so the bearing's cap screws into a ledge at the sleeve's
top, over the servo, not into lugs across that ring, and the cables can wind round the
coupler through the body's whole turn.
"""
```

### 3. "You can't edit the drawing"

> You can't make a circle in the middle of the face. You can't edit the drawing.

The first camera mount cut a hole between the eyes. Claude took Pollen's eye apart in the model (glass, glasses frame, lens cap, a dummy M12 lens, nothing behind it) and moved the camera into the big eye, where its own M12 lens takes the dummy's place:

```python
# cad/src/camera.py
"""... Pollen's eyes each carry an M12 lens behind their glass, held in the lens cap's bore.
The OV4689's lens is an M12 too, so it takes the big eye's place: the ring sits in
lens_cap_d40's bore just behind the glass, and none of Pollen's parts change. ..."""

def holder_body():
    x0, x1 = PLATE_X - PLATE_T, PLATE_X
    body = _box_x(x0, x1, *PLATE_Y, *PLATE_Z)
    ...
    for y, z in _holes():  # four standoffs forward to the camera board
        body += _disc_x(STANDOFF_R, x1 - 0.5, BASE_X, y, z) & outline
        body -= _disc_x(SCREW_CLEAR / 2, x0 - 1, BASE_X + 1, y, z)
    ...
```

<img src="../site/story/img/still_0795.jpg" width="560" alt="Render of the head: the camera board behind the big eye">

### 4. "Is everything ready to print?"

> Is everything ready for option A to be printed?

"Ready" meant a clean fit check: no point of Pollen's kept shells inside a new part, no two new parts overlapping, and no arm touching anything over its whole swing.

```python
# cad/src/check_fit.py
def report(label, solid, refs=KEPT):
    clean = True
    for ref in refs:
        hits = fit.inside(solid, fit.reference_points(ref))
        if len(hits):
            clean = False
            ...
            print(f"  COLLISION {label} x {ref}: {len(hits)} points ({where})")
    if clean:
        print(f"  ok {label}")
    return clean
```

…followed by every new part against every other (`OVERLAP`) and each arm swept through nine angles of its range (`SWEEP`).

### 5. "Remove the four wire holders"

> In C1's body_down there are four wire holders, and no wire comes up there. Can we remove them?

Pollen's part is a mesh, so this edit ran outside the CAD kernel, with trimesh and manifold3d. Each clip is cut down to the floor following the wall's real curve. The first result removed more than expected and was re-checked with sections before printing.

```python
# cad/mesh_fixes/body_down_no_clips.py
cuts = []
for o, u, w in [((5, 77.5), (1, 0), (-3.0, 3.0)), ((17, 128), (10.5, -9), (-3.5, 3.5))]:
    ...
    for oo, uu in [(o, u), mirror(o, u)]:
        cuts.append(cutter(oo, uu, vlo, vhi, FLOOR, RING, ring_in - 0.5, ring_in))
        cuts.append(cutter(oo, uu, vlo, vhi, RING, TOP, ring_in - 0.5, reach))

M = mf.Manifold(mf.Mesh(vert_properties=..., tri_verts=...))
for c in cuts: M = M - c
```

---

## The scripts

All in [`cad/`](../cad/). Run each with `cadgen +0.8.0 run src/<file>.py`.

| Script | What it makes or checks |
| --- | --- |
| `fetch_reference.py` | downloads Pollen's MJCF and meshes into `reference/` (run once) |
| `lib/reference.py` | Pollen's MJCF at the home pose, in mm: joint axes, bodies, meshes |
| `lib/meshes.py`, `lib/faceted.py` | sections and holes of Pollen's meshes; meshes as faceted solids |
| `lib/layout.py` | the numbers every part shares (heights, radii, screw places) |
| `lib/servos.py` | MG90S and MG996R envelopes, pockets and ear holes |
| `lib/drive.py` | the head-drive builders, from a `DriveSpec` |
| `lib/stewart.py` | Stewart IK and statics: the six rod forces and each motor's torque |
| `lib/fit.py` | points inside solids, for the fit checks |
| `head_drive.py` | crank arm, Stewart plate, plate spacer, speaker tray |
| `base_a.py` | foot, bearing cap, yaw coupler |
| `base.py` | bearing adapter (and option B's base) |
| `electronics.py` | electronics bay, controller card (fit model) |
| `camera.py` | camera holder, head tray (`hub_shelf`), eye-window placeholders |
| `antenna.py` | antenna holders and interfaces |
| `robot_a.py` | the whole assembly, Pollen's parts as faceted shells |
| `check_fit.py` | collisions, overlaps and arm sweeps; clean = only `ok` lines |
| `torque_report.py` | servo load per pose, head and yaw |
| `print_a.py`, `exports.py` | parts laid flat for printing; STL, 3MF, STEP, GLB |
| `sim_a.py`, `sim_run.py` | the MuJoCo model and its checks ([SIM.md](../cad/SIM.md)) |
| `*_b.py`, `body_b.py` | option B (bigger body, MG996R, Pi inside): designed, never built |
| `mesh_fixes/*.py` | edits to Pollen's meshes (outside cadgen) |

`cad/STEP/robot_a_new_parts.step` holds every new part as a solid, for any CAD program.

### What didn't run in cadgen

- **Mesh repairs** to Pollen's parts (head_back's antenna fittings and rim corners, the glasses frame's centre hole, body_down's clips): trimesh and manifold3d. Global smoothing was tried and rejected. Pictures: [images/mesh_fixes/](images/mesh_fixes/).
- **Plate layouts**, the eye spacer rings and the printed antenna whips were scratch scripts. Some were lost when a scratchpad was cleared; the printed files survive in `2-print/`, and two scripts are in `cad/mesh_fixes/`.

---

## How to rebuild

From the `cad/` folder, with uv installed:

```bash
python3 src/fetch_reference.py               # once: Pollen's MJCF and meshes into reference/
cadgen +0.8.0 run src/robot_a.py             # the assembly
cadgen +0.8.0 run src/check_fit.py           # must print only "ok" lines
cadgen +0.8.0 run src/torque_report.py       # servo load per pose
cadgen +0.8.0 run src/exports.py a           # STL, 3MF, STEP, GLB
cadgen +0.8.0 run src/sim_a.py               # the MuJoCo model (then sim_run.py, see SIM.md)
```

`check_fit.py` takes a group to save time: `plate`, `base`, `camera`, `electronics` or `antenna`. The scripts were written in the text-to-cad repository's `models/` folder, so check the paths in [cad/README.md](../cad/README.md) if a script can't find `reference/`.

To change a part: edit its number or its function, re-run `check_fit.py` for its group, take a snapshot, then re-export. If the part holds something you bought, measure that first.

---

## Numbers

- 15 Claude sessions, about 4,500 prompts.
- 64 CAD commits, 32 software commits.
- 77 parts in the first option A assembly, 12 of them new printed parts.
- Fit check results after the bearing change: option A 36 parts clean, option B 28.
