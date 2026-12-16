# Simulating option A

Option A runs in MuJoCo before any part is bought: the same physics Pollen's SDK uses for its own simulator, on Pollen's model with option A's servos, masses and parts.

## Why MJCF, not URDF

The head hangs on six rods from six cranks: a closed loop. URDF describes trees only, so it cannot hold the head up. Pollen's MJCF closes the loops with five `connect` equalities (the sixth rod is the tree's own branch), and Pollen's SDK simulates that file. Option A's model is that file, changed by `src/sim_a.py`.

## Running it

```bash
python3 src/fetch_reference.py                      # once: Pollen's MJCF and meshes
cadgen +0.8.0 run src/sim_a.py                      # writes MJCF/ (gitignored)
uv run --no-project --with mujoco --with numpy --with pillow python src/sim_run.py
uv run --no-project --with mujoco mjpython -m mujoco.viewer --mjcf MJCF/scene_a.xml   # by hand (macOS: mjpython; elsewhere python)
```

`sim_a.py` needs cadgen (it places option A's parts and reads their masses); `sim_run.py` and the viewer need only MuJoCo. Rebuild `MJCF/` after any change to the parts. In the viewer, geom group 4 holds the shells: switch it off to see inside.

### Using your measured rods

The commands above keep Pollen's 85 mm rods. To use your own ball-to-ball length, set `rod_mm` in your calibration file and rebuild from the `cad` directory. For the supplied 105 mm example:

```bash
cadgen +0.8.0 run src/sim_a.py --calibration ../5-software/calibration.json
uv run --no-project --with mujoco --with numpy python src/check_sim_rods.py 105
uv run --no-project --with mujoco --with numpy python src/sim_run.py --no-render
```

The runner reads the length from the exported scene. Rebuild after changing the file. The check takes the expected length in millimetres and tests all six rods, the five closed loops and a small nod. Use `85` for the reference build.

The cranks stay level at home. The 105 mm rods lift the head about 22.56 mm. The model stretches each rod mesh along its length and estimates its mass and inertia at constant density. It does not measure the mass of your hardware.

## What `sim_a.py` changes in Pollen's model

| | Pollen | Option A |
| --- | --- | --- |
| Servos | an ideal position actuator, 20 N.m | MG90S at 5 V: torque clipped at 0.184 N.m, kp 1.32 N.m/rad (full torque 8 deg off target), kv 0.0175 N.m.s/rad (torque falls to zero at the no-load 10.5 rad/s) |
| Rod ball joints | a motor's friction, 0.1 N.m | an RC ball link's, 0.002 N.m |
| Body turn | +-160 deg | +-90 deg, 0.01 N.m drag (bearing and cables) |
| Antennas | unlimited | +-90 deg |
| Head | 0.280 kg | 0.331 kg: the hub, sound card, amplifier and shelf added, the antenna servos 4.6 g lighter each (`torque_report.extras_a`) |
| Turning body | 0.782 kg | 0.821 kg: the bay, controller and cables added, the six head servos lighter |
| Visuals | Dynamixels, tricap, main plate, arms, foot, Arducam, eye lenses | option A's printed parts, MG90S and boards, each on the body it moves with |
| Eye camera | the Arducam, centre, 80 deg | the OV4689's lens in the big eye, 53.8 deg vertical (84 across) |
| Time step | 2 ms | 1 ms, implicitfast: Pollen's loop closures settle in 2 ms and chatter at a 2 ms step |

The joints and actuators keep Pollen's names (`yaw_body`, `stewart_1..6`, `right_antenna`, `left_antenna`), and the eye camera keeps `eye_camera`, so Pollen's simulator code finds them.

## What `sim_run.py` checks (last run)

- **Home:** the loops stay closed (0.000 mm open); the head settles 0.7 mm under its home (the servos' droop under the head's weight); each holds 15% of stall at most.
- **Head poses**, the everyday workspace's corners (+-15 deg roll/pitch, +-30 yaw, +-5 mm), each on a 1 s minimum-jerk ramp from `lib/stewart.py`'s IK: the head lands within 0.5-1.1 mm and 0.2-1.2 deg of the pose asked for (2.1 mm, 3.5 deg for all three angles at once), the servos 1-4 deg behind their targets, peaking at 19-45% of stall. These agree with `torque_report.py`'s statics.
- **Body turn**, 90 deg: a step saturates the servo (100%) and arrives in 0.28 s; the 0.75 s minimum-jerk ramp peaks at 73% of stall, of which about half is the servo's own speed limit (its torque falls as it speeds up) and half the body's inertia. The 0.75 s limit stands.
- Renders in `tmp/sim/`: `studio.png`, `inside.png` (shells hidden), `eye_camera.png`.

## The HobbyBackend against it

The backend the robot will run is the one the sim tests: it turns Pollen's targets into nine servo angles, and here those angles go to `data.ctrl` instead of the RP2040.

1. **Targets:** the head pose goes through the Stewart IK (Pollen's, or `lib/stewart.py: ik`) to `stewart_1..6`; `yaw_body` and the antennas pass through. One actuator per servo, in radians, the joint's zero at Pollen's home: the calibration file maps these to pulse widths on the robot.
2. **Limits the backend owns, not the servo:** the body turns no faster than 90 deg in 0.75 s (minimum-jerk); the head stays inside the everyday workspace; every target is ramped, never stepped. The sim shows what breaking them does (the step above).
3. **Rate:** send at 50 Hz, as the RP2040 will, and hold the last target between sends.
4. **No feedback:** report the last command as the present position, as on the robot. The sim knows the true angles (`data.qpos`); a test can compare them, the backend must not use them.

## What the sim can't show

- **Servo behaviour inside the box:** the MG90S's deadband (a few microseconds of pulse, about 0.5 deg), its jitter, gear backlash and its actual stiffness are estimates; the real servo holds tighter or looser than kp says. Measure one: pulse width against angle, and the droop under a known weight.
- **Supply sag:** every servo gets a clean 5 V; on the robot nine starting at once pull the adapter's voltage down.
- **Feedback and faults:** hobby servos report nothing; the sim can't model a stalled or burnt servo the robot wouldn't notice.
- **Contact:** Pollen's collision meshes aren't fetched, so parts pass through each other; `check_fit.py` is the collision check.
- **Cables:** their drag is one number on the body's turn; their spring through the neck isn't modelled.
