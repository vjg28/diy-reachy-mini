# CAD

Every new part is Python CAD code, written with [text-to-cad](https://github.com/earthtojake/text-to-cad) (build123d underneath). Pollen's geometry is read from their MJCF and meshes, so each part is placed on Pollen's real joint axes and checked against Pollen's shells before printing.

## Rebuild

From a text-to-cad install (v0.8):

```bash
cd cad
python3 src/fetch_reference.py               # Pollen's MJCF and meshes into reference/
cadgen +0.8.0 run src/robot_a.py             # the assembly
cadgen +0.8.0 run src/check_fit.py           # fit checks: no collision, no overlap
cadgen +0.8.0 run src/torque_report.py       # servo load per pose
cadgen +0.8.0 run src/exports.py a           # STL, 3MF, STEP, GLB
```

<!-- TODO: check these run from this folder (paths were relative to models/reachy_mini_hobby/). -->

| Script | Parts |
| --- | --- |
| `head_drive.py`, `lib/drive.py` | crank arm, Stewart plate, plate spacer, speaker tray |
| `base_a.py` | foot, bearing cap, yaw coupler |
| `base.py` | bearing adapter |
| `electronics.py` | electronics bay, controller card |
| `camera.py` | camera holder, head tray (`hub_shelf`), eye windows |
| `antenna.py` | antenna holders, antenna interface |
| `robot_a.py` | the assembly, Pollen's parts as faceted shells |
| `check_fit.py`, `torque_report.py` | checks |
| `print_a.py`, `exports.py` | parts laid on the bed, file exports |
| `sim_a.py`, `sim_run.py` | MuJoCo simulation ([SIM.md](SIM.md)) |
| `lib/` | Pollen's MJCF at home pose, Stewart statics, servo envelopes, fit tests |
| `*_b.py`, `body_b.py` | Option B (bigger body, MG996R, Raspberry Pi): designed, never built |

`STEP/robot_a_new_parts.step` holds the new parts as solids, for any CAD program.

## Mesh fixes

Pollen publishes simulation meshes, not CAD, and some print with visible facets. Three shells were repaired feature by feature, without changing any dimension (global smoothing was tried and rejected). Before/after pictures: `../docs/images/mesh_fixes/`.

| Part | Fix |
| --- | --- |
| head_back | antenna fittings and the four rim-lip corners rebuilt as true geometry |
| glasses frame | centre hole (Pollen's Pi camera) closed with a 1.35 mm plug |
| body_down | the four unused cable clips removed |

`mesh_fixes/` has the scripts that survived (`body_down_no_clips.py`, `antenna_print.py`). The rest (plate layouts, the head_back rebuild, the glasses plug, the eye spacers) are being recovered from the build sessions.
