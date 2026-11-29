"""The USB link to the RP2040 servo board (firmware/main.py), plus a simulated board.

Protocol: `T us0 .. us8` sets nine pulses; `?` answers `NOW us0 .. us8`; the board prints
`READY ...` when it (re)starts and `HOLD` after 0.5 s without a `T` line.
"""

from __future__ import annotations

import logging
import threading
import time

log = logging.getLogger("reachy.hardware")

RP2040_VID = 0x2E8A


def find_port() -> str | None:
    from serial.tools import list_ports

    ports = [p.device for p in list_ports.comports() if p.vid == RP2040_VID]
    return ports[0] if ports else None


class Board:
    """Real servo board over USB serial. Thread-safe for one writer."""

    simulated = False

    def __init__(self, port: str | None = None):
        import serial

        self.port = port or find_port()
        if not self.port:
            raise RuntimeError("No RP2040 found: check the USB cable to the foot (data cable) and macOS's 'Allow accessory' prompt.")
        self.s = serial.Serial(self.port, 115200, timeout=0)
        self._rx = ""
        self._lock = threading.Lock()
        self.resets = 0
        self.last_sent: list[int] | None = None
        time.sleep(0.1)
        self._drain()
        self.version = self._version()

    def _version(self) -> int:
        """Firmware v2 answers `V` with VERSION 2 (and takes tenths of a us); v1 answers ERR."""
        with self._lock:
            self._rx = ""
            self.s.write(b"V\n")
            end = time.monotonic() + 0.5
            while time.monotonic() < end:
                time.sleep(0.02)
                self._drain()
                for line in self._rx.splitlines():
                    p = line.split()
                    if len(p) == 2 and p[0] == "VERSION":
                        return int(p[1])
                    if line.startswith("ERR"):
                        return 1
        return 1

    def _drain(self) -> None:
        data = self.s.read(4096).decode(errors="replace")
        if not data:
            return
        self._rx = (self._rx + data)[-4096:]
        for line in data.splitlines():
            line = line.strip()
            if line.startswith("READY"):
                self.resets += 1
                log.warning("servo board (re)started: %s", line)
            elif line and not line.startswith(("NOW", "HOLD")):
                log.info("board: %s", line)

    def now(self, timeout: float = 1.0) -> list[int] | None:
        """The nine pulses the board is sending right now."""
        with self._lock:
            self._drain()  # log anything pending, then throw it away: an old NOW line left in
            self.s.reset_input_buffer()  # the USB buffer would be read as this reply (stale pulses)
            self._rx = ""
            self.s.write(b"?\n")
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                time.sleep(0.02)
                self._drain()
                for line in self._rx.splitlines():
                    p = line.split()
                    if len(p) == 10 and p[0] == "NOW":
                        return [int(v) for v in p[1:]]
        return None

    def send(self, us: list[float]) -> None:
        fmt = (lambda v: f"{v:.1f}") if self.version >= 2 else (lambda v: str(int(round(v))))
        with self._lock:
            self.s.write(("T " + " ".join(fmt(v) for v in us) + "\n").encode())
            self._drain()
        self.last_sent = list(us)

    def close(self) -> None:
        self.s.close()


class SimBoard:
    """Stands in for the board: remembers pulses, moves nothing. `port="sim"`."""

    simulated = True
    port = "sim"

    def __init__(self, start: list[int] | None = None):
        self.resets = 0
        self.last_sent = list(start) if start else None
        self.sent_count = 0

    def now(self, timeout: float = 1.0) -> list[int] | None:
        return list(self.last_sent) if self.last_sent else None

    def send(self, us: list[int]) -> None:
        self.last_sent = list(us)
        self.sent_count += 1

    def close(self) -> None:
        pass
