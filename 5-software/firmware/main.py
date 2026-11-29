"""Option A's servo controller: an RP2040-Zero turning the laptop's targets into servo pulses.

MicroPython (copy this file to the board as main.py). Nine servos on GP0-GP8, each on its own
hardware PWM channel (GP0/1 slice 0, GP2/3 slice 1, GP4/5 slice 2, GP6/7 slice 3, GP8 slice 4),
all at 50 Hz.

The laptop sends one line per tick over USB serial, 50 times a second:

    T <us0> <us1> ... <us8>\n      pulse widths in microseconds, in servo order (below);
                                   v2 also takes tenths ("1500.3")

and may also send:

    ?\n                            reply with the pulses now being sent
    D\n                            demo: sweep every servo slowly (bench test, Wokwi)
    V\n                            reply "VERSION 2" (v1 boards answer ERR)

v2, smoothness: each new target becomes a straight RAMP from the pulse now being
sent, over one laptop tick (RAMP_MS), recomputed every LOOP_MS. Before, the board applied a
target at its own 20 ms tick: its clock and the laptop's beat against each other, so some
ticks got two targets (one dropped: a double step) and some none (a pause). Pulses are also
set to 0.1 us now (duty_ns), not whole microseconds.

Watchdog: if no T line arrives for 0.5 s, the servos hold their last pulses (they keep their
position, as a hobby servo can't go limp safely under the head's weight) and the board says
"HOLD" once. A hardware watchdog resets the board if this loop ever stalls; it is armed only
once the laptop sends its first command, so mpremote can still stop the loop and copy a new
main.py onto an idle board.

Staggered start: at power-up the servos get their home pulse one at a time, 150 ms apart, so
nine motors never jump at once and pull the 5 V supply down.

The body's turn is slew-limited here too, so a bad command can't spin it faster than 90 degrees
in 0.75 s (the backend limits it first).
"""

import math
import sys
import time

import select
from machine import PWM, WDT, Pin

# servo order on the wire = GP number
NAMES = ("stewart_1", "stewart_2", "stewart_3", "stewart_4", "stewart_5", "stewart_6", "yaw", "antenna_right", "antenna_left")
PINS = tuple(range(9))
FREQ = 50
PERIOD_US = 1_000_000 // FREQ
US_MIN, US_MAX, US_HOME = 500, 2500, 1500
TICK_MS = 20
LOOP_MS = 5  # v2: the ramp is recomputed this often (the PWM latches it every 20 ms)
RAMP_MS = 20  # v2: a new target is reached this long after it arrives (one laptop tick)
VERSION = 2
TIMEOUT_MS = 500
STAGGER_MS = 150
# largest change per 20 ms tick, in us (None: no limit). 2000 us span = 180 deg, so 90 deg in
# 0.75 s = 1000 us / 37.5 ticks = 26.7 us per tick
SLEW_US = (None, None, None, None, None, None, 26, None, None)  # per 20 ms tick

pwms = []
for p in PINS:
    pwm = PWM(Pin(p))
    pwm.freq(FREQ)
    pwm.duty_ns(0)  # no pulse: the servo stays limp until its turn in the staggered start
    pwms.append(pwm)

target = [US_HOME] * 9
now_us = [US_HOME] * 9


def write(i, us):
    pwms[i].duty_ns(int(us * 1000))


def clamp(us):
    return US_MIN if us < US_MIN else US_MAX if us > US_MAX else us


def parse(line):
    """A T line's nine pulses, clamped; None if the line is malformed."""
    parts = line.split()
    if len(parts) != 10 or parts[0] != "T":
        return None
    try:
        return [clamp(round(float(v), 1)) for v in parts[1:]]
    except ValueError:
        return None


def step(cur, goal, limit):
    if limit is None:
        return goal
    d = goal - cur
    return cur + (limit if d > limit else -limit if d < -limit else d)


def ramp(start, goal, elapsed_ms, ramp_ms=RAMP_MS):
    """Where a ramp from `start` to `goal`, begun `elapsed_ms` ago, is now."""
    if elapsed_ms >= ramp_ms:
        return goal
    f = elapsed_ms / ramp_ms if elapsed_ms > 0 else 0.0
    return start + (goal - start) * f


def main():
    global target
    ramp_from = list(now_us)
    ramp_t0 = time.ticks_ms()
    wdt = None
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    buf = ""
    last_rx = time.ticks_ms()
    holding = False
    demo = False
    for i in range(9):
        write(i, US_HOME)
        time.sleep_ms(STAGGER_MS)
    print("READY", " ".join(NAMES))
    while True:
        t0 = time.ticks_ms()
        while poll.poll(0):
            ch = sys.stdin.read(1)
            if ch in ("\n", "\r"):
                line, buf = buf.strip(), ""
                if not line:
                    continue
                if line == "?":
                    print("NOW", " ".join(str(int(round(v))) for v in now_us))
                elif line == "V":
                    print("VERSION", VERSION)
                elif line == "D":
                    demo = True
                    wdt = wdt or WDT(timeout=2000)
                    print("DEMO")
                else:
                    goal = parse(line)
                    if goal is None:
                        print("ERR", line[:40])
                    else:
                        ramp_from, ramp_t0 = list(now_us), t0  # ramp from where we are now
                        target, demo, holding = goal, False, False
                        last_rx = t0
                        wdt = wdt or WDT(timeout=2000)
            elif len(buf) < 120:
                buf += ch
        if demo:
            s = time.ticks_ms() / 1000
            target = [US_HOME + int(400 * math.sin(s * 0.8 + i * 0.7)) for i in range(9)]
        elif not holding and time.ticks_diff(t0, last_rx) > TIMEOUT_MS:
            holding = True
            target = list(now_us)
            ramp_from = list(now_us)
            print("HOLD")
        el = time.ticks_diff(t0, ramp_t0)
        for i in range(9):
            want = target[i] if demo else ramp(ramp_from[i], target[i], el)
            lim = SLEW_US[i]
            now_us[i] = step(now_us[i], want, None if lim is None else lim * LOOP_MS / TICK_MS)
            write(i, now_us[i])
        if wdt:
            wdt.feed()
        time.sleep_ms(max(0, LOOP_MS - time.ticks_diff(time.ticks_ms(), t0)))


if __name__ == "__main__":
    main()
