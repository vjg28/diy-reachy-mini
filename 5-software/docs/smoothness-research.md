# Making the hobby Reachy Mini move smoothly: research and ranked plan

This is research only; no code was changed.

**Evidence labels used below.** **[measured-here]** means I computed it from this project's code (`5-software/`) and the cached retargeted moves (`data/hf/plans/*.npz`, 22 dances and 106 emotions). **[source]** means a datasheet, an official document or code. **[forum]** means anecdotes from forums or vendor blogs. **[inference]** means my own engineering reasoning, not measured.

---

## 0. Bottom line

The biggest smoothness problems are probably on the laptop side, not in the servos. Four were found in the current code; all are cheap to fix and none needs new hardware.

1. **Two unsynchronised 50 Hz clocks.** `moves.play()`, the idle behaviour and the voice wobble each run their own thread that calls `set_target()` and then sleeps 20 ms. The control loop samples whatever target is current on its own 20 ms clock. `stop.wait(0.02)` does not subtract compute time. In a synthetic test on this Mac, with a 7 ms busy control loop alongside, the producer ran at **39.6 Hz against the loop's 50.0 Hz** [measured-here]. So roughly every 5th control tick sees no new target, and the next tick sees a double step. That is a periodic stutter at the beat frequency (≈10 Hz in that test; 2–3 Hz at best). This is the same aliasing problem that firmware v2 already fixes between the laptop and the board, but here it happens inside the laptop.
2. **The 900 µs/s speed cap clips several dances.** The cap is ≈81°/s at the servo. Frames above it: `simple_nod` 15.8 %, `chicken_peck` 13.4 %, `chin_lead` 10.1 %, `yeah_nod` 6.1 % [measured-here]. On those moves the 95th-percentile tracking error is 58–185 µs (5–17° of crank). With a 3000 µs/s cap it falls, for example from 134 to 33 µs on `simple_nod`. Clipping turns sine-like nods into triangle waves with lag, then catch-up, and it clips each of the six Stewart servos independently. When only some joints saturate, the head leaves its intended pose and wobbles off-axis.
3. **The follower's "never overshoot" rule causes velocity jumps.** When a step would pass the target, the code sets velocity to zero in one tick. In simulation it stops from 440–540 µs/s (40–49°/s) in one tick, at 2–5× the 9000 µs/s² limit. On recorded moves this produces about 1 such acceleration spike per second of dance, and 0.7 per second of emotion, summed over the 6 Stewart servos [measured-here]. On a 1.5 Hz, 150 µs sine it produced spikes of \~45 000 µs/s² at the reversals.
4. **Slow motion sits in the deadband regime.** Of all moving samples, 49 % (dances) and 84 % (emotions) change by less than 5 µs per 20 ms frame, that is under 250 µs/s [measured-here]. An analog MG90S has a deadband of roughly 4–8 µs [source/forum]. So most slow motion advances in deadband-sized jumps (≈0.4–0.7° at the crank) rather than continuously. Software cannot fully fix this on analog servos; it can only avoid making it worse. The real fixes are a smaller deadband (digital or bus servos) and possibly a higher frame rate.

Firmware v2 (uncommitted in `firmware/main.py`) already does several useful things: it ramps to each new target over 20 ms, recomputes every 5 ms and uses 0.1 µs duty resolution. But the laptop still sends `int(round(us))` from `robot.py`, so the tenths are never used. Commit and flash v2. The tenths themselves matter little, because 1 µs ≈ 0.09° is below the deadband.

---

## 1. MG90S / analog micro servo behaviour

| Property | Value | Evidence |
|---|---|---|
| Deadband | Seller sheets: 1–5 µs (MG90S), 5–7 µs (generic 9 g); independent guides: **4–8 µs analog, 1–2 µs digital**; ServoEasing docs: \~5 µs | [forum/vendor]. No original Tower Pro/Sky Star sheet with a deadband figure could be retrieved. Treat 5 ± 3 µs as the planning value and **measure it** (section 8). |
| Your scale | 11.1 µs/° → 5 µs ≈ 0.45° at the crank. A 40 mm crank tip then moves ≈0.31 mm | [inference] arithmetic |
| Speed | 0.10 s/60° at 4.8 V, 0.08 s/60° at 6 V (no load) → ≈600°/s ≈ 6 700 µs/s | [vendor spec] |
| Stall torque, current | 1.8 kg·cm at 4.8 V; \~0.8 A stall at 5 V (from the owner's build notes); 6 servos together 3–5 A | [vendor/guide] |
| Gear backlash | "2–4° free play" for SG90/MG90S-class | [guide, not measured] |
| Internal loop | Analog: the control chip drives one motor burst per input pulse (stretched pulse), so the effective loop rate equals the frame rate (50 Hz). Digital: an internal loop of \~300–400 Hz, independent of the frame rate | [guide] + Pololu measurements |
| Effect of frame rate | Pololu measured on an analog servo that holding effort (the share of time the motor pushes back) rises with pulse rate: low at 10 Hz, most of the time at 100 Hz. On a digital servo, performance did not depend on pulse frequency. | [measured, Pololu blog 17] |
| Safe frame rate | Many servos work at 100–330 Hz, but some analog ones glitch away from 50 Hz. Higher rates mean more heat and current. Anecdotes: Futaba analog at 200 Hz was fine; an analog servo got hot, then glitchy, as the rate rose. | [forum] |

**Small step changes.** A step smaller than the deadband does nothing. A ramp accumulates error until it crosses the deadband, and then the servo makes one quick, high-gain burst. Analog servos use proportional drive with large gain near the edge. That is the "staircase": step size ≈ the deadband, step rate = command speed / deadband. At 100 µs/s with a 5 µs deadband, that is 20 steps/s, which reads as a stutter; at 25 µs/s it is 5 visible ticks/s [inference from the mechanism]. Stick-slip in plastic or metal gear trains adds a static-friction threshold on top of this. No numbers for the MG90S were found.

**Faster updates than 50 Hz.** Sending new targets faster than the PWM frame rate does nothing: the RP2040 latches the compare value at the counter wrap, once per frame [RP2040 datasheet, PWM double-buffering]. A higher **frame rate** (100 Hz, a 10 ms period) is the lever that could matter for an analog servo:
- the servo makes more, smaller drive bursts, so it is stiffer and the deadband jumps are smaller and more frequent;
- the cost is more holding current and heat, which matters here because the Stewart servos carry the head's weight all the time.

This is plausible but not documented specifically for the MG90S: [forum] plus Pololu's holding-effort measurement. The MG996R is sold by Tower Pro as "digital", but many clones are analog, so check yours before raising its rate.

## 2. Timing jitter

- **Laptop jitter, measured here** with deadline-based sleep (`next_t += 0.02`) and 7 ms of variable compute: mean 20.01 ms, SD 1.55 ms, p1 17.1 ms, p99 23.2 ms, max 33.8 ms [measured-here].
- **Producer threads** using `stop.wait(0.02)` / `time.sleep(0.02)` after their work drift low: 25.2 ms mean, i.e. 39.6 Hz, in the same test. The busy-wait holds the GIL, which exaggerates this; real numpy IK releases the GIL in places. Even 1 ms of overhead gives 47.6 Hz, a 2.4 Hz beat [measured-here + inference].
- **macOS.** App Nap and timer coalescing can delay timers badly when a process is in the background: reports range from 16 ms loops measuring 20+ ms to app timers delayed 10 s. App Nap is never applied to the foreground app. `appnope` (PyPI) disables it for a Python process [source: Apple forums, Apple power-efficiency PDF, appnope].
- **How much jitter matters with firmware v2.** The board ramps each target in over 20 ms and the PWM samples it on the board's own 20 ms clock. A ±3 ms arrival error then changes one frame's step by about ±15 %, roughly ±1 µs on a typical 7 µs step, which is below the deadband and so invisible. A 34 ms outlier produces one \~14 ms hold [inference from the v2 code]. So after v2, ordinary jitter is a minor problem. The internal laptop beat (item 0.1) is not fixed by v2, because the laptop itself sends repeated targets.
- **Best practice, in increasing effort:**
  1. one clock: sample every trajectory at the control tick's own timestamp;
  2. deadline scheduling (`next_t += TICK`), which is already done in `_loop`;
  3. firmware ramping, which v2 already does;
  4. timestamped setpoints with a fixed playout delay (jitter buffer, e.g. 2 frames = 40 ms) and slow playout-rate correction to absorb clock drift, as audio jitter buffers do;
  5. sending a short look-ahead (e.g. 3 future frames) so the board can interpolate with a spline instead of linearly.

  Steps 4–5 are worth doing only if section 8 still shows timing artefacts after steps 1–3.
- **Sub-µs PWM.** RP2040 PWM at 50 Hz has a 16-bit counter; the clock divider is ≈38, so one count ≈ 0.3 µs. v2's `duty_ns` already uses it. The gain is negligible against a 5 µs deadband, and dithering below the deadband does nothing useful (section 3).

## 3. Trajectory shaping

- **Minimum-jerk** (quintic, Flash & Hogan 1985) suits point-to-point gotos. Pollen uses it by default (`time_trajectory`: `10t³ − 15t⁴ + 6t⁵`), and the owner's `goto_target` already uses it.
- **Streaming smoothing.** Replace the P-velocity follower plus snap with a **critically damped second-order filter**, a spring-damper with ζ = 1, applied in joint/pulse space:

  ```
  a = ωn²·(w − u) − 2·ωn·v
  v += a·dt
  u += v·dt
  ```

  with ωn = 2π·3 Hz ≈ 19 rad/s, which gives about 50 ms of effective lag (similar to today's FOLLOW_S). Velocity stays continuous, it never overshoots for a step, and it needs no snap rule. Keep the speed and acceleration limits only as safety clamps, set above normal use (section 9, item 2). An alternative, if the limits must stay active: brake with `v_des = sign(e)·min(vmax, sqrt(2·amax·|e|))`, which reaches the target with zero velocity.
- **Offline pre-filtering of recorded moves.** The cached plans contain spikes: 99th-percentile joint speed up to 7 900 µs/s on `chicken_peck`, and single-frame maxima up to 21 000 µs/s, probably from the safety lift or IK near limits [measured-here]. Apply a zero-phase low-pass in joint space once, at plan time. For example, a 2nd-order Butterworth at 5–6 Hz with `filtfilt` adds no lag, so it stays in sync with the sound. Pollen's speech sway oscillators are 0.25–2.2 Hz [source: `speech_tapper.py`], and the dances are mostly below \~3 Hz, so 5–6 Hz keeps the content [inference].
- **Input shaping** (Singer & Seering; Klipper's practical version) is worth adding only if a measured ringing frequency exists. A ZV shaper adds 0.5/f of smoothing delay (50 ms at 10 Hz); MZV adds 0.75/f [source: Klipper docs]. At a 50 Hz command rate you can only shape below \~25 Hz. Measure first (section 8); a light head on stiff 105 mm rods may not ring at all.
- **Staircase at slow speed.** Software options are limited.
  - (a) Avoid long creeping tails: min-jerk spends its last \~10 % of time covering <1 % of the distance. On analog servos that tail is below the deadband, which shows up as a "settle twitch" after a move [inference]. Accept it, or end gotos where the remaining error is below the deadband.
  - (b) Prefer moves with some speed over very slow drifts; the idle "breathing" is the worst case.
  - (c) Raising the frame rate to 100 Hz halves the burst interval (an experiment, section 9).
  - (d) Use servos with a 1–2 µs deadband (hardware).
- **Dithering.** It is standard and measured for hydraulic valves; for hobby servos there are only anecdotes. Dither must be at or below the frame rate (≤25 Hz at 50 Hz), which is a visible tremor on a light head, and it adds buzz and heat to servos already holding the head. Recommendation: do not use it [forum/inference; no measurements found].
- **Deadband and backlash compensation without feedback.** You cannot know which side of the deadband a servo sits on. A one-sided approach helps static precision (ServoEasing's "Precision" easing approaches every target from below to take up backlash [source]) but adds motion, so it is wrong for animation. The useful version: on velocity reversals, add `h·tanh(v/v0)` with h ≈ deadband/2 + measured backlash and v0 ≈ 30 µs/s. That reduces the dead pause at each reversal. It is risky if h is too big, so tune it from the laser test (section 8) [inference].

## 4. Stewart-platform specifics

- **Task space vs joint space.** Interpolate poses in task space, as both Pollen and the owner do with `linear_pose_interpolation` / `interpolate_pose`. Between 20 ms frames, IK is nearly linear, so per-frame joint-space interpolation gives an almost identical result [inference]. What matters is where **nonlinear limits** act:
  - per-joint speed or acceleration clamps on six servos break the IK consistency, and the head then follows a pose nobody commanded;
  - fix: compute a single scale factor s = min over joints of (limit / demand) and slow the whole trajectory's time by it, or apply limits in task space.

  Linear filters, like the critically damped filter above, applied identically to all six joints keep consistency to first order [inference].
- **Backlash on a parallel platform.** Each crank has independent free play: 2–4° gives 1.4–2.8 mm at a 40 mm crank tip [guide figure + arithmetic]. The platform pose is then undetermined inside a small 6-D "play" region. Gravity preloads all six gear trains one way most of the time, so play shows up when the **load** reverses:
  - fast pitch or roll reversals;
  - head acceleration larger than gravity's share;
  - poses where a rod's force changes sign.

  The result is a wobble or knock at the extremes of dances. Mitigations:
  - keep peak head accelerations moderate (the filters above);
  - add a light elastic preload (a spring or rubber band between head and base) so every leg stays loaded one way. This is a common animatronics practice; there is no measured data for this robot [inference].
- **Kinematic amplification.** Near the workspace edges the Jacobian amplifies joint error into pose error. Retargeting that keeps the head near the centre (the owner already scales by `ROT_SCALE` 0.7 and `XY_SCALE` 0.4) also reduces visible wobble [inference].

## 5. What Pollen's Reachy Mini does [source: `pollen-robotics/reachy_mini` main, read today]

- **Daemon loop:** `control_loop_frequency = 50.0` Hz (`daemon/backend/robot/backend.py`), deadline sleep with a "Control loop took too long" debug log, and loop-frequency stats published once per second.
- **Servos:** 6× XL330-M288-T (Stewart), 2× XL330-M077-T (antennas), XC330-M288 (body) [Seeed spec sheet]. 4096 counts/rev ≈ 0.088°, with no meaningful deadband. Position mode (`operating_mode: 3`), **P only: 300 for the Stewart servos, 200 for the body, I = D = 0** (`hardware_config.yaml`).

  I found no profile-velocity, acceleration or filter setting in `backend.py` or the config. Pollen sends 50 Hz setpoints and lets the servo's fast internal loop, with a deliberately soft P gain, act as the low-pass. That compliance is a large part of why their motion looks smooth. The hobby build has to reproduce it in software, because an analog MG90S is a stiff, high-gain bang-bang-ish loop around a 5 µs deadband [inference].
- **`goto_target`:** task-space interpolation; methods `linear`, `minjerk` (default), `ease_in_out`, and `cartoon` (overshooting back-ease).
- **`play_move`:** evaluates the move at **its own playback timestamp**, at `play_frequency = 100` Hz by default. Recorded moves use `bisect` and then lerp (joints) plus pose interpolation (head). This is the "single clock" pattern recommended in item 1 below.
- **Speech:**
  - `speech_tapper.SwayRollRT` turns audio loudness, through a VAD with attack/release and an envelope follower, into six sinusoidal oscillators:
    - pitch: 2.2 Hz, 4.5°
    - yaw: 0.6 Hz, 7.5°
    - roll: 1.3 Hz, 2.25°
    - x: 0.35 Hz, 4.5 mm
    - y: 0.45 Hz, 3.75 mm
    - z: 0.25 Hz, 2.25 mm
  - It emits one offset per **50 ms hop** (20 Hz).
  - `head_wobbler` schedules each hop at the audio's playback timestamp (PTS + sink latency), so motion stays locked to the sound.
  - Consequence for the hobby build: 20 Hz offsets fed straight in would step every 50 ms. Interpolate or filter them; the critically damped filter does this.
- **Conversation app** (`moves.py`): the movement manager targets 60 Hz (`CONTROL_LOOP_FREQUENCY_HZ = 60.0`; its docstring says 100), "phase-aligned via a monotonic clock", and blends layers (primary move + speech wobble + tracking), with 0.4 s antenna blends.

**Other projects.**
- **Pololu Maestro:** speed is in 0.25 µs per 10 ms, acceleration in 0.25 µs/10 ms/80 ms (0–255). Acceleration 4 ≈ 1250 µs/s² of speed change per second. It is the same speed-plus-acceleration-limit approach the owner already uses, done in firmware at the frame rate [source: Pololu docs/forum].
- **ServoEasing (Arduino):** easing curves on a 20 ms raster in µs. It warns that a \~5 µs deadband causes stutter at slow speed, and suggests an EMA low-pass if the input already varies slowly [source].
- **James Bruton (XRobots) "servo smoothing":** an EMA, `pos = 0.95·pos + 0.05·target` per tick, i.e. a first-order low-pass [source: Hackaday 2021, XRobots/ServoSmoothing].
- **Bottango:** keyframes with Bézier curves evaluated on the host and streamed to an Arduino or PCA9685. No documented smoothing settings beyond the curves were found [Adafruit guide].
- **Hobby-servo cascade controllers** (Hackaday 2024): external sensing of motor and shaft to beat backlash. This confirms that the stock analog loop is built for "go and hold", not smooth tracking [source; no numbers given].
- **Disney-style animatronics** with hobby servos mostly rely on these same tools: curves, low-pass filtering, preloaded linkages, and better servos. I found no measured, published Disney data on hobby servos, so treat anything beyond this as folklore.

## 6. Hardware options

| Option | Deadband / feedback | Approx. price | Notes |
|---|---|---|---|
| Keep MG90S, add a bulk cap and power fixes | - | <$3 | 1000–2200 µF low-ESR at the servo rail, short thick wires (18 AWG). A guide suggests 470–1000 µF at distribution plus 100 µF per servo on long runs. The owner's notes dropped the capacitor because the RP2040 is USB-powered; but supply sag also makes **all servos twitch together**, which a capacitor addresses. Also check the 5 V supply (6 A or more) and the 3 A-rated KCD11 rocker switch carrying 5 A peaks. |
| Stagger PWM phases | - | free | All 5 slices start in phase, so 9 drive bursts coincide. Offset each slice's counter (CHn_CTR via `machine.mem32`) by \~2 ms to spread current peaks [inference; PCA9685 libraries expose the same per-channel on-time offset]. |
| Tower Pro MG90D (digital) | 1 µs listed | \~$9–10 (Adafruit $9.95) | Same size and speed as the MG90S, 2.1–2.4 kg·cm; a near drop-in. Digital servos hold harder (more buzz and heat under constant load). |
| EMAX ES08MD II (digital) | 1 µs listed | \~$11–14 | 12–13 g; check spline and horn fit. |
| KST micro digital (e.g. X08 series) | \~1 µs typical | \~$30–45 | Higher quality gearing and less backlash (vendor claim); expensive ×6. |
| **Feetech SCS0009** (TTL bus servo, feedback) | 1024 steps/300° ≈ 0.29°, reads position, load, temperature | \~$15–19 | The closest analogue to Pollen's design: position feedback, an on-board loop, soft gains possible. Needs a half-duplex UART on the RP2040 and a firmware rewrite. Check fit and torque (listings conflict: 0.7 to 2.3 kg·cm). |
| Dynamixel XL330-M288 (Pollen's) | 4096/rev | \~$24 each | Pollen's mechanism geometry assumes these; the biggest change of all. |
| PCA9685 board | 12-bit at 50 Hz ≈ 4.9 µs per step (≈0.44°) | \~$3–10 | **Worse resolution than the RP2040's \~0.3 µs.** Useful only for channel count or I²C offload; it does not help smoothness here. |

## 7. Ranked changes (most impact per effort first)

| # | Change | Where | Concrete parameters | Expected effect | Risk |
|---|---|---|---|---|---|
| 1 | **One clock: the control loop samples trajectories at its own tick time.** `play()`, idle and voice register a trajectory function `f(t)` (or a plan + t0) instead of calling `set_target` from their own sleeping threads. At minimum, switch those producers from `stop.wait(0.02)` to deadline scheduling. | laptop | Sample at the same `now` already used in `_loop` (as `goto_target` does with `_traj`, and as Pollen's `play_move` does). | Removes the 2–10 Hz beat stutter: duplicate or skipped targets every few ticks [measured 39.6 vs 50 Hz] | Low; refactor only |
| 2 | **Raise the per-servo speed cap and scale the limits jointly.** | laptop | `MAX_SLEW_US_S` 900 → **3000** (≈270°/s, under half the MG90S no-load 6 700 µs/s); `ACCEL_US_S2` 9000 → **30 000–40 000**. If any Stewart channel would exceed the cap, scale the time step for all six (or skip clamping and rely on item 4's offline filter). Keep a hard ceiling (e.g. 4000 µs/s) for safety. | Dances keep their shape (e.g. `simple_nod` 95 % error 134 → 33 µs); no off-axis wobble from partial saturation | More current and heat at peaks; confirm the supply (item 6) and the collision margin at higher speeds |
| 3 | **Replace the follower with a critically damped second-order filter** (or sqrt-braking); delete the zero-velocity snap. | laptop | ζ = 1, ωn = 2π·3 Hz (try 2.5–4 Hz); limits from item 2 only as safety clamps | Removes the measured \~1 acceleration spike/s (2–5× limit) at stops and reversals; continuous velocity | Low; slightly different lag feel, tune ωn by eye |
| 4 | **Offline zero-phase low-pass of the retargeted plans in joint space**, plus clipping of the spike frames. | laptop | 2nd-order Butterworth, fc = 5–6 Hz, `scipy.signal.filtfilt` on the pulse trajectories at plan time; bump `RETARGET_VERSION` to invalidate the cache | Removes the 7 900–21 000 µs/s spikes from lifts and IK; no added latency, sound stays in sync | Low; very sharp moves (`grid_snap`, `chicken_peck`) get a bit softer |
| 5 | **Commit and flash firmware v2; send tenths.** | firmware + laptop | Already written; change `int(round(v))` to `round(v, 1)` in `robot.py`'s send | Removes the laptop–board beat (double or zero steps). Tenths: negligible gain | Low; v2 is uncommitted, test the HOLD and watchdog path |
| 6 | **Power hygiene.** | hardware | 1000–2200 µF low-ESR at the servo rail; verify the 5 V ≥6 A supply; measure sag (section 8); optional PWM phase stagger | Removes simultaneous twitches during fast moves (if present) | Very low |
| 7 | **Interpolate or filter speech offsets** (20 Hz hops) and any other <50 Hz source. | laptop | Covered by item 3 if all sources go through the filter | No 50 ms steps during speech | Low |
| 8 | **Try a 100 Hz PWM frame rate** on one analog servo, then all. | firmware | `FREQ = 100`; then RAMP and LOOP stay as is, and the PWM latches twice as often. Watch case temperature after 10 min holding the head (stop above \~55–60 °C) and listen for buzz | Possibly finer, less staircase-like slow motion and a stiffer head. Not proven for the MG90S | Medium: heat, buzz, some analog servos misbehave; do not apply to an analog MG996R without testing |
| 9 | **Backlash preload** (a light spring or elastic between head and base) and reversal pre-compensation. | hardware / laptop | Preload: a few N, enough to keep each leg loaded one way. Pre-compensation: h·tanh(v/30 µs/s) with h from the laser test | Less knock or wobble at dance extremes | Medium: extra load and heat; h too large adds a visible jump |
| 10 | **Input shaper**, only if a ringing frequency is measured. | laptop | ZV at the measured f (delay 0.5/f) | Removes ringing after stops | Low, but adds latency; useless if no ringing |
| 11 | **Jitter buffer with timestamped setpoints**, only if section 8 still shows timing artefacts after items 1 and 5. | firmware + laptop | Fixed 40 ms playout delay, ±1 % playout-rate trim | Removes the residual 30 ms+ outlier holds | Medium effort, adds 40 ms latency |
| 12 | **Better servos.** | hardware | Cheapest test: 1–2 MG90D or ES08MD II (\~$10–14) on one leg, compared side by side in the slow-motion test. Biggest step: SCS0009 bus servos (\~$15–19 ×6 plus firmware) | 1 µs deadband removes most of the staircase. Feedback (SCS0009) enables real compliance, like Pollen's | Cost; fit; digital servos run hotter while holding |

Not recommended:
- **Dither:** visible tremor and heat, with no measured benefit for hobby servos.
- **PCA9685 for smoothness:** coarser than the RP2040.
- **Sending lines faster than the PWM frame rate:** the extra lines are not latched.

## 8. Measuring jerkiness without an encoder

1. **Laser-pointer deadband and backlash test (best, cheap).**
   - Tape a laser pointer, or a long straw with a mirror, to one crank horn and project onto a wall 2 m away. At that distance 0.1° moves the spot ≈3.5 mm.
   - Command +1 µs every 0.5 s and mark the spot. The step count before the first move is the deadband.
   - Reverse direction and count again; the extra is deadband plus backlash.
   - Repeat at 50 Hz and 100 Hz frame rate, and under gravity load (on the robot) vs unloaded. This gives h for the reversal compensation (item 9).
2. **Video tracking.**
   - Stick a high-contrast marker on the head: a 2–3 cm ArUco tag, or a bright dot. Put the phone on a tripod 30–50 cm away and record in **240 fps slow-motion**. A 30 fps webcam is only good below \~15 Hz: enough for beats and wobble, not for 25 Hz effects.
   - Track the marker with OpenCV (`cv2.aruco` pose, or a colour-threshold centroid), giving position against time.
   - Smooth lightly (Savitzky-Golay, about 9–15 samples at 240 fps) and differentiate to velocity and acceleration.
3. **Metrics** (run the same move before and after each change, at least 3 takes each):
   - **Stall fraction:** share of frames where marker speed is under a threshold while the commanded motion is moving. This captures the staircase and stutter.
   - **Velocity spectrum (FFT):** peaks at 2–10 Hz that are not in the command reveal beats (item 1) or resonance. The decay after an abrupt stop gives the ringing frequency (item 10).
   - **Smoothness index:** log dimensionless jerk, or SPARC (spectral arc length; Balasubramanian et al. 2012/2015), computed on the speed profile. Lower jerk and SPARC closer to 0 mean smoother. Both are standard in motor-control research.
   - **Tracking lag/error:** cross-correlate the marker trajectory with the commanded head pose (from the log of `_cmd`) to get latency, then compare amplitude for clipping (item 2).
4. **Timing log (no camera).** Log `time.monotonic()` and a per-target sequence number at each control tick. Count ticks where the target did not change while a move was playing (item 1) and the interval histogram. On the board, log `ticks_us` arrival deltas for a minute via `?`-style replies.
5. **Supply sag.** Use a multimeter with min/max hold on the servo rail during the fastest dance, or wire a 2:1 divider into a spare RP2040 ADC pin and log it. More than 0.3–0.5 V of dip means item 6 matters.

## 9. What is folklore vs measured

- **Measured here:**
  - the producer rate vs the control rate;
  - the laptop loop jitter numbers;
  - the clipping percentages and tracking error at 900 vs 3000 µs/s;
  - the follower's snap acceleration spikes;
  - the share of slow motion below 5 µs/frame;
  - the spike speeds in the cached plans.

  All were computed from the owner's code and data, in simulation, with no hardware in the loop.
- **Measured by others:** Pololu's holding-effort vs pulse-rate scope traces; Klipper's shaper durations; the XL330 resolution; the RP2040 PWM latching (datasheet).
- **Vendor or forum, unverified:** every deadband number (1–8 µs), the 2–4° backlash, "100–330 Hz is fine", "analog overheats at 200 Hz", the digital-servo prices, and SCS0009 torque.
- **Inference:** the staircase step rate, the effect of v2 under jitter, the backlash and preload behaviour on the platform, the 5–6 Hz filter cutoff, and the reversal pre-compensation.

## Sources

- Pololu, "Servo control interface in detail" (pulse rate vs holding effort): https://www.pololu.com/blog/17
- Pololu Maestro channel settings (speed and acceleration units): https://www.pololu.com/docs/0j40/4.b ; https://forum.pololu.com/t/clarification-of-maestro-speed-control-and-acceleration-control/17541
- RC servo fundamentals (deadband 4–8 / 1–2 µs, internal loop rates, backlash, current, capacitors): https://applied-ee.github.io/embedded/docs/motor-control/servo-position-control/rc-servo-fundamentals/
- ServoEasing (µs raster, deadband stutter, Precision easing): https://github.com/ArminJo/ServoEasing
- Hackaday, smooth servo motion (Bruton EMA): https://hackaday.com/2021/09/03/smooth-servo-motion-for-lifelike-animatronics ; https://github.com/XRobots/ServoSmoothing
- Hackaday, cascade servo control without motor surgery: https://hackaday.com/2024/03/21/vastly-improved-servo-control-now-without-motor-surgery
- Adafruit "Animating Animatronics" (Bottango): https://learn.adafruit.com/animating-animatronics
- Klipper input shaping: https://www.klipper3d.org/Resonance_Compensation.html
- Analog vs digital servo rate anecdotes: https://forums.parallax.com/discussion/82616/servo-refresh-rate-limit ; https://groups.google.com/g/comp.robotics.misc/c/0iIVdF16DoA ; https://diydrones.com/forum/topics/maximum-safe-servo-pwm-pulse
- MG90S seller specs / deadband claims: https://manuals.plus/asin/B07L6FZVT1 ; https://manuals.plus/asin/B0BWJ41FZB ; https://coolcomponents.co.uk/products/mg90s-digital-metal-gear-servo
- MG90D: https://www.adafruit.com/products/1143 ; https://core-electronics.com.au/micro-servo-high-torque-metal-gear.html
- EMAX ES08MD II: https://altitudehobbies.com/products/emax-es08md-8g-digital-metal-gear-servo ; https://amainhobbies.com/emax-es08mdii-13g-digital-metal-gear-servo-emx-sv-0276/p667828
- Feetech SCS0009: https://www.pakronics.com.au/products/feetech-scs0009-ultra-compact-servo-6v-2-3kg-for-amazing-hand-ss100067882 ; https://shop.sb-components.co.uk/products/feetech-scs009-6v-2-3kg-serial-bus-servo-metal-gearbox-servos-for-rc-h
- macOS App Nap and timers: https://developer.apple.com/forums/thread/769347 ; https://www.apple.com/media/us/osx/2013/docs/OSX_Power_Efficiency_Technology_Overview.pdf ; https://pypi.org/project/appnope/
- Reachy Mini SDK (read via the GitHub API): https://github.com/pollen-robotics/reachy_mini. Files: `src/reachy_mini/daemon/backend/robot/backend.py`, `daemon/backend/abstract.py` (`play_move`), `utils/interpolation.py`, `motion/recorded_move.py`, `motion/head_wobbler.py`, `motion/speech_tapper.py`, `assets/config/hardware_config.yaml`
- Reachy Mini docs (goto, set_target, play_move): https://huggingface.co/docs/reachy_mini/main/SDK/python-sdk
- Reachy Mini conversation app `moves.py`: https://github.com/pollen-robotics/reachy_mini_conversation_app
- Reachy Mini servo models: https://wiki.seeedstudio.com/reachymini_platforms_reachy_mini_hardware/
- Background literature: Flash & Hogan 1985, "The coordination of arm movements" (minimum jerk); Singer & Seering 1990, "Preshaping command inputs to reduce system vibration" (input shaping); Balasubramanian et al. 2012/2015 (SPARC smoothness metric); RP2040 datasheet §4.5 (PWM).
- Analysis scripts (`speeds.py`, `speeds2.py`, `snaps.py`, `snaps2.py`, `jit.py`) were one-off and are not kept in this repo.
