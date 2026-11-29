# Rod-length study

Scripts behind [docs/SIMULATION.md](../../docs/SIMULATION.md). They import the robot's own code (`5-software/src/reachy`: `kinematics`, `collision`, `robot.Limits`) and the robot's 3D model (`media/robot_a.glb`), and change neither.

| Script | What it makes |
| --- | --- |
| `study.py` | `media/sim/study.json` (every number in the doc) and the tables, printed as Markdown; then calls `plots.py` |
| `study.py --rod 98.5` | A report for one rod length against Pollen's 85 mm and our 105 mm. Takes about a minute |
| `plots.py` | The PNG plots in `media/sim/`, from `study.json` |
| `videos.py` | `rods_85_vs_105.mp4`, `wrong_rod_setting.mp4`, their `_poster.jpg` and `rods_85_vs_105.gif` (MuJoCo renders) |
| `common.py`, `scene.py` | Shared helpers: rod length, reachability checks, the full-shell collision test; the MuJoCo scene |

## Run

You need [uv](https://docs.astral.sh/uv/) and, for the videos, `ffmpeg` on the path. From the repo root:

```bash
DEPS="--with numpy --with scipy --with matplotlib --with trimesh --with pillow --with mujoco"
cd tools/sim_study
uv run --no-project --python 3.12 $DEPS python study.py --rod 98.5   # your rods, ~1 min
uv run --no-project --python 3.12 $DEPS python study.py              # all numbers and plots, ~10 min
uv run --no-project --python 3.12 $DEPS python videos.py             # the videos, ~10 min
```

`videos.py --quick` renders at 12 fps to check framing. Meshes for MuJoCo are cached in `tmp/sim_study/` (gitignored).

## What "reachable" means here

A head pose counts as reachable when:

1. `kinematics.ik` solves it inside the CAD joint limits, and every arm stays within the software's ±45° (`robot.Limits.joint`);
2. the head and body shells stay at least 3 mm apart (`Limits.min_gap_mm`). The study checks the **full** shells from `media/robot_a.glb` (head front, head back, neck, mic top against the body top), vertex to vertex. It also reports what the robot's own guard (`collision.py`, a smaller point cloud) says, because the two differ: see the doc's "Findings".

"With lift" means the head may also rise up to 20 mm (`Limits.z`) to clear the body, which is what the robot's software does (`collision.lift_to_safe`). The MuJoCo scenes are kinematic: every part is placed from IK/FK each frame, no physics. Physics of the servos is `cad/src/sim_a.py` + `cad/src/sim_run.py` (see `cad/SIM.md`).
