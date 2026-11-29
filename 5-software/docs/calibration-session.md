# Head calibration session (10 minutes, a ruler)

Why: the arms' "level" pulses were set by eye with no rods, and the servos have no feedback. The head touched the body's front-right edge at poses the CAD says are clear, and a photo shows it twisted \~5 deg to the robot's right. Until this is measured, the software keeps a 17 mm safety allowance (`clearance_offset_mm`), which limits how far the head can tilt and turn.

## Steps

1. Power-up order as usual. Then put the head at the CAD neutral (arms level): `uv run reachy pose` (no arguments = neutral, 0 mm, not the 10 mm awake height).
2. Hold a ruler upright on the table and measure, in mm, from the table to the underside of the white head at its four corners, about 1.5 cm in from both edges: front-left, front-right, back-left, back-right (left/right as the ROBOT sees them).
3. Also measure the table to the highest point of the green body (checks the foot height: the model says 185 mm).
4. Twist: looking down from above, how many degrees the head is turned relative to the green body, and to which side (the first photo: \~5 deg to the robot's right = -5).
5. Give the numbers to Claude, or run `uv run reachy calibrate --fl .. --fr .. --bl .. --br .. --twist -5 --body-top ..` It writes `head_trim` into calibration.json and lowers `clearance_offset_mm` to a small margin, then shows the result with the camera before any bigger motion.
