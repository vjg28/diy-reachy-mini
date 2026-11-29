"""The servo firmware's logic, run on the laptop with stand-ins for MicroPython's hardware modules."""
import importlib.util
import sys
import types
from pathlib import Path

import pytest

FW = Path(__file__).resolve().parents[1] / "firmware" / "main.py"


def _load(path):
    machine = types.ModuleType("machine")

    class PWM:
        def __init__(self, pin): self.ns = 0
        def freq(self, f): pass
        def duty_ns(self, ns): self.ns = ns

    machine.PWM, machine.Pin, machine.WDT = PWM, lambda p: p, lambda timeout: None
    select = types.ModuleType("select")
    select.poll, select.POLLIN = lambda: None, 1
    t = types.ModuleType("time")
    t.ticks_ms, t.ticks_diff, t.sleep_ms = (lambda: 0), (lambda a, b: a - b), (lambda ms: None)
    saved = {k: sys.modules.get(k) for k in ("machine", "select", "time")}
    sys.modules.update(machine=machine, select=select, time=t)
    try:
        spec = importlib.util.spec_from_file_location(f"fw_{path.stem}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod


@pytest.fixture(scope="module")
def fw():
    machine = types.ModuleType("machine")

    class PWM:
        def __init__(self, pin): self.ns = 0
        def freq(self, f): pass
        def duty_ns(self, ns): self.ns = ns

    machine.PWM, machine.Pin, machine.WDT = PWM, lambda p: p, lambda timeout: None
    select = types.ModuleType("select")
    select.poll, select.POLLIN = lambda: None, 1
    t = types.ModuleType("time")
    t.ticks_ms, t.ticks_diff, t.sleep_ms = (lambda: 0), (lambda a, b: a - b), (lambda ms: None)
    saved = {k: sys.modules.get(k) for k in ("machine", "select", "time")}
    sys.modules.update(machine=machine, select=select, time=t)
    try:
        spec = importlib.util.spec_from_file_location("fw_main", FW)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)  # __name__ != "__main__": main() does not run
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod


def test_parse_takes_tenths_and_clamps(fw):
    assert fw.parse("T 1500.34 1500 1500 1500 1500 1500 1500 1500 3000") == [1500.3] + [1500] * 7 + [2500]
    assert fw.parse("T 1 2") is None and fw.parse("X 1 2 3 4 5 6 7 8 9") is None


def test_ramp(fw):
    assert fw.ramp(1500, 1520, 0) == 1500
    assert fw.ramp(1500, 1520, 10) == pytest.approx(1510)
    assert fw.ramp(1500, 1520, 25) == 1520


def test_write_uses_sub_microsecond_duty(fw):
    fw.write(0, 1500.3)
    assert fw.pwms[0].ns == 1500300


def _simulate(fw, jitter_ms, ramped):
    """Laptop sends a slow ramp every ~20 ms (with jitter); the board latches PWM every 20 ms.
    Returns the per-period changes the servo sees."""
    import random
    random.seed(1)
    sends, t = [], 0.0
    for k in range(300):
        t += 20 + random.uniform(-jitter_ms, jitter_ms)
        sends.append((t, 1500 + 0.3 * k * 20 / 20 * 10))  # 3 us per tick
    out, cur, frm, t0, goal, j = [], 1500.0, 1500.0, 0.0, 1500.0, 0
    for step in range(1, 1500):
        now = step * (fw.LOOP_MS if ramped else fw.TICK_MS)
        while j < len(sends) and sends[j][0] <= now:
            frm, t0, goal = cur, sends[j][0], sends[j][1]
            j += 1
        cur = fw.ramp(frm, goal, now - t0) if ramped else goal
        if now % 20 == 0:
            out.append(cur)
    import numpy as np
    return np.diff(out)


def test_ramps_remove_double_steps_and_pauses(fw):
    import numpy as np
    old = _simulate(fw, 3.0, ramped=False)
    new = _simulate(fw, 3.0, ramped=True)
    # old: the two clocks beat, so some periods get 0 and some 2 steps; new: close to even
    assert np.std(old[10:250]) > 2 * np.std(new[10:250])


def test_v1_boots_into_the_stored_pose(monkeypatch):
    import builtins, io, json
    fw1 = _load(Path(__file__).resolve().parents[1] / "firmware" / "main_v1.py")
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda p, *a, **k: io.StringIO(json.dumps([1400] * 9)) if p == "/boot.json" else real_open(p, *a, **k))
    assert fw1.boot_pulses() == [1400] * 9
    monkeypatch.setattr(builtins, "open", lambda p, *a, **k: (_ for _ in ()).throw(OSError()) if p == "/boot.json" else real_open(p, *a, **k))
    assert fw1.boot_pulses() == [1500] * 9


def test_sleep_pulses_are_the_calibrated_sleep_pose():
    from reachy.firmware_tools import sleep_pulses
    us = sleep_pulses()
    assert len(us) == 9 and all(500 <= v <= 2500 for v in us)
