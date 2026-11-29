"""Step 3.2-3.3 drive tests: short, non-interactive runs that each move gently and then exit.

Every move ramps from where the board is now (asked with `?`) to the goal, so nothing jumps.
After a run the board keeps holding its last pulses (firmware HOLD), so runs chain.

    uv run tools/drive_test.py ping                 # link check: board alive, pulses now sent
    uv run tools/drive_test.py home                 # ramp all channels to 1500 us and hold
    uv run tools/drive_test.py level                # ramp GP0-5 to their saved level pulses
    uv run tools/drive_test.py wiggle 3             # GP3 nods +-80 us three times (pin check)
    uv run tools/drive_test.py sweep 3 --amp 200    # GP3 slowly to +-200 us and back
    uv run tools/drive_test.py set 3 1540           # GP3 ramps to 1540 us and holds (offset finding)
    uv run tools/drive_test.py save 3 1540          # record 1540 us as stewart_4's home
    uv run tools/drive_test.py load --amp 150       # GP0-5 move together: supply brown-out test
    uv run tools/drive_test.py watchdog             # stop talking: board must print HOLD and keep still

Calibration goes to calibration.json (servo name -> home pulse in us).
"""

import argparse
import json
import math
import sys
import time
from pathlib import Path

import serial
from serial.tools import list_ports

NAMES = ("stewart_1", "stewart_2", "stewart_3", "stewart_4", "stewart_5", "stewart_6", "yaw", "antenna_right", "antenna_left")
HOME = 1500
MAX_AMP = 300  # never more than +-300 us around home on the stewart arms
RATE = 300.0  # ramp speed, us per second
TICK = 0.02
CAL = Path(__file__).resolve().parent.parent / "calibration.json"


class Board:
    def __init__(self, port):
        self.s = serial.Serial(port, 115200, timeout=0)
        self.rx = ""
        self.resets = 0
        time.sleep(0.1)
        self.drain()

    def drain(self):
        data = self.s.read(4096).decode(errors="replace")
        if data:
            self.rx += data
            for line in data.splitlines():
                line = line.strip()
                if line.startswith("READY"):
                    self.resets += 1
                    print("  board:", line, "<- the board (re)started")
                elif line and not line.startswith("NOW"):
                    print("  board:", line)

    def now(self):
        self.rx = ""
        self.s.write(b"?\n")
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            time.sleep(0.02)
            self.drain()
            for line in self.rx.splitlines():
                p = line.split()
                if len(p) == 10 and p[0] == "NOW":
                    return [int(v) for v in p[1:]]
        return None

    def send(self, us):
        self.s.write(("T " + " ".join(str(int(round(v))) for v in us) + "\n").encode())
        self.drain()

    def hold(self, us, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.send(us)
            time.sleep(TICK)

    def ramp(self, start, goal):
        span = max(abs(g - s) for s, g in zip(start, goal))
        n = max(1, int(span / RATE / TICK))
        for k in range(1, n + 1):
            f = k / n
            self.send([s + (g - s) * f for s, g in zip(start, goal)])
            time.sleep(TICK)
        return list(goal)


def find_port():
    ports = [p.device for p in list_ports.comports() if p.vid == 0x2E8A]
    if not ports:
        sys.exit("No RP2040 found: check the USB cable (data, not charge-only) and macOS's 'Allow accessory' prompt.")
    return ports[0]


def check_channel(n):
    if not 0 <= n <= 8:
        sys.exit("channel is 0-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("ping", "home", "level", "wiggle", "sweep", "set", "save", "load", "watchdog"))
    ap.add_argument("ch", nargs="?", type=int)
    ap.add_argument("us", nargs="?", type=int)
    ap.add_argument("--amp", type=int, default=None)
    ap.add_argument("--port")
    a = ap.parse_args()

    if a.cmd == "save":
        check_channel(a.ch)
        cal = json.loads(CAL.read_text()) if CAL.exists() else {}
        cal.setdefault("home_us_by_gp", {})[f"GP{a.ch}"] = a.us
        CAL.write_text(json.dumps(cal, indent=2) + "\n")
        print(f"saved GP{a.ch} home = {a.us} us ({a.us - HOME:+d} from 1500) in {CAL.name}")
        return

    b = Board(a.port or find_port())
    cur = b.now()
    if cur is None:
        sys.exit("The board didn't answer '?'. Is firmware/main.py on it? Try unplugging and replugging its USB.")
    print("pulses now:", " ".join(f"{NAMES[i]}={v}" for i, v in enumerate(cur)))

    if a.cmd == "ping":
        print("link OK")
        return

    if a.cmd == "home":
        cur = b.ramp(cur, [HOME] * 9)
        b.hold(cur, 1.0)
        print("all at 1500 us; the board holds it")

    elif a.cmd == "level":
        cal = json.loads(CAL.read_text()) if CAL.exists() else {}
        homes = cal.get("home_us_by_gp", {})
        goal = [homes.get(f"GP{i}", HOME) for i in range(9)]
        cur = b.ramp(cur, goal)
        b.hold(cur, 1.0)
        print("arms level (calibration.json):", " ".join(f"GP{i}={v}" for i, v in enumerate(goal[:6])))

    elif a.cmd == "wiggle":
        check_channel(a.ch)
        amp = min(a.amp or 80, MAX_AMP)
        base = list(cur)
        print(f"wiggling GP{a.ch} ({NAMES[a.ch]}) +-{amp} us, 3 times")
        for _ in range(3):
            for d in (amp, -amp):
                g = list(base); g[a.ch] = base[a.ch] + d
                cur = b.ramp(cur, g)
                b.hold(cur, 0.25)
        cur = b.ramp(cur, base)
        b.hold(cur, 0.3)

    elif a.cmd == "sweep":
        check_channel(a.ch)
        amp = min(a.amp or 100, MAX_AMP)
        base = list(cur)
        print(f"sweeping GP{a.ch} ({NAMES[a.ch]}) to +-{amp} us around {base[a.ch]}")
        for d in (amp, -amp, 0):
            g = list(base); g[a.ch] = base[a.ch] + d
            cur = b.ramp(cur, g)
            b.hold(cur, 0.6)

    elif a.cmd == "set":
        check_channel(a.ch)
        if a.us is None or abs(a.us - HOME) > MAX_AMP:
            sys.exit(f"give a pulse within 1500 +- {MAX_AMP}")
        g = list(cur); g[a.ch] = a.us
        cur = b.ramp(cur, g)
        b.hold(cur, 0.5)
        print(f"GP{a.ch} ({NAMES[a.ch]}) at {a.us} us ({a.us - HOME:+d})")

    elif a.cmd == "load":
        amp = min(a.amp or 150, MAX_AMP)
        base = list(cur)
        print(f"GP0-5 together, +-{amp} us, 3 cycles: watch for READY (a brown-out reset)")
        t0 = time.monotonic()
        while time.monotonic() - t0 < 3 * 2 * math.pi / 2.0:
            off = amp * math.sin((time.monotonic() - t0) * 2.0)
            b.send([base[i] + off if i < 6 else base[i] for i in range(9)])
            time.sleep(TICK)
        cur = b.ramp(cur, base)
        b.hold(cur, 0.5)
        print("load test:", "PASS, no reset" if b.resets == 0 else f"FAIL, board reset {b.resets}x: supply sagging")

    elif a.cmd == "watchdog":
        b.hold(cur, 0.3)
        b.rx = ""
        print("silent for 1 s...")
        end = time.monotonic() + 1.0
        while time.monotonic() < end:
            time.sleep(0.05)
            b.drain()
        print("watchdog:", "PASS, HOLD seen" if "HOLD" in b.rx else "FAIL, no HOLD")
        after = b.now()
        print("still holding:", after == cur, after)

    if b.resets:
        print(f"WARNING: the board restarted {b.resets}x during this run")


if __name__ == "__main__":
    main()
