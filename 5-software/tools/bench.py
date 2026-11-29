"""Bench test from the laptop: stream servo targets to the RP2040 at 50 Hz.

    uv run tools/bench.py --find            # which port is the RP2040 on?
    uv run tools/bench.py --sweep 0         # servo on GP0, gently +-300 us around home
    uv run tools/bench.py --home            # every servo at 1500 us (centre)
    uv run tools/bench.py --demo            # board sweeps all nine by itself

The port is found automatically (Raspberry Pi USB id); pass --port to choose one.
Pulses are microseconds, servo order as firmware/main.py's NAMES. Stop with Ctrl-C: the board
holds the last pulses after 0.5 s without a line.
"""

import argparse
import math
import sys
import time

import serial
from serial.tools import list_ports

HOME = 1500
RPI_VID = 0x2E8A  # Raspberry Pi: every RP2040 running MicroPython


def find_ports():
    return [p.device for p in list_ports.comports() if p.vid == RPI_VID]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", help="serial port (default: the RP2040 found by USB id)")
    ap.add_argument("--find", action="store_true", help="print the RP2040's port and stop")
    ap.add_argument("--sweep", type=int, choices=range(9), metavar="0-8", help="sweep this servo +-300 us around home")
    ap.add_argument("--home", action="store_true", help="hold all nine at 1500 us")
    ap.add_argument("--demo", action="store_true", help="ask the board to sweep all nine itself")
    a = ap.parse_args()

    ports = [a.port] if a.port else find_ports()
    if not ports:
        sys.exit("No RP2040 found. Is it plugged in (without holding BOOT) and flashed with MicroPython?")
    if a.find:
        print("\n".join(ports))
        return
    if a.sweep is None and not (a.home or a.demo):
        ap.error("choose --sweep N, --home or --demo")

    with serial.Serial(ports[0], 115200, timeout=0) as s:
        print("RP2040 on", ports[0], "- Ctrl-C to stop")
        if a.demo:
            s.write(b"D\n")
        t0 = time.monotonic()
        try:
            while True:
                if not a.demo:
                    us = [HOME] * 9
                    if a.sweep is not None and not a.home:
                        us[a.sweep] = HOME + int(300 * math.sin((time.monotonic() - t0) * 1.5))
                    s.write(("T " + " ".join(map(str, us)) + "\n").encode())
                reply = s.read(256)
                if reply:
                    print(reply.decode(errors="replace"), end="")
                time.sleep(0.02)
        except KeyboardInterrupt:
            print("\nstopped: the board holds the last position")


if __name__ == "__main__":
    main()
