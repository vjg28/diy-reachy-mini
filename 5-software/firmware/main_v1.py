"""Option A's servo controller: an RP2040-Zero turning the laptop's targets into servo pulses.

MicroPython (copy this file to the board as main.py). Nine servos on GP0-GP8, each on its own
hardware PWM channel (GP0/1 slice 0, GP2/3 slice 1, GP4/5 slice 2, GP6/7 slice 3, GP8 slice 4),
all at 50 Hz.

The laptop sends one line per tick over USB serial, 50 times a second:

    T <us0> <us1> ... <us8>\n      pulse widths in microseconds, in servo order (below)

and may also send:

    ?\n                            reply with the pulses now being sent
    D\n                            demo: sweep every servo slowly (bench test, Wokwi)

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
TIMEOUT_MS = 500
STAGGER_MS = 150
# largest change per 20 ms tick, in us (None: no limit). 2000 us span = 180 deg, so 90 deg in
# 0.75 s = 1000 us / 37.5 ticks = 26.7 us per tick
SLEW_US = (None, None, None, None, None, None, 26, None, None)

pwms = []
for p in PINS:
    pwm = PWM(Pin(p))
    pwm.freq(FREQ)
    pwm.duty_ns(0)  # no pulse: the servo stays limp until its turn in the staggered start
    pwms.append(pwm)



def boot_pulses():
    """The pose to start in: /boot.json on the board (the calibrated SLEEP pose, written by
    `reachy firmware boot-pose`), else 1500 us everywhere. Starting in the sleep pose means a
    reset or a USB re-plug does not jerk the head to the uncalibrated centre (v1.1)."""
    try:
        import json

        with open("/boot.json") as f:
            v = json.load(f)
        if isinstance(v, list) and len(v) == 9:
            return [clamp(int(x)) for x in v]
    except Exception:
        pass
    return [US_HOME] * 9


target = [US_HOME] * 9
now_us = [US_HOME] * 9


def write(i, us):
    pwms[i].duty_ns(us * 1000)


def clamp(us):
    return US_MIN if us < US_MIN else US_MAX if us > US_MAX else us


def parse(line):
    """A T line's nine pulses, clamped; None if the line is malformed."""
    parts = line.split()
    if len(parts) != 10 or parts[0] != "T":
        return None
    try:
        return [clamp(int(v)) for v in parts[1:]]
    except ValueError:
        return None


def step(cur, goal, limit):
    if limit is None:
        return goal
    d = goal - cur
    return cur + (limit if d > limit else -limit if d < -limit else d)


def main():
    global target
    wdt = None
    poll = select.poll()
    poll.register(sys.stdin, select.POLLIN)
    buf = ""
    last_rx = time.ticks_ms()
    holding = False
    demo = False
    start = boot_pulses()
    for i in range(9):
        now_us[i] = target[i] = start[i]
        write(i, start[i])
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
                    print("NOW", " ".join(str(v) for v in now_us))
                elif line == "D":
                    demo = True
                    wdt = wdt or WDT(timeout=2000)
                    print("DEMO")
                else:
                    goal = parse(line)
                    if goal is None:
                        print("ERR", line[:40])
                    else:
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
            print("HOLD")
        for i in range(9):
            now_us[i] = step(now_us[i], target[i], SLEW_US[i])
            write(i, now_us[i])
        if wdt:
            wdt.feed()
        time.sleep_ms(max(0, TICK_MS - time.ticks_diff(time.ticks_ms(), t0)))


if __name__ == "__main__":  # true for main.py on MicroPython (v2 ran with this guard)
    main()
