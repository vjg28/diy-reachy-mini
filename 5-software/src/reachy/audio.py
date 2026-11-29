"""Sound for the hobby Reachy Mini: the speaker, the microphone and their quirks.

Hardware facts this module is built around:

- The robot's sound card is a C-Media "USB PnP Sound Device". It sometimes drops off USB,
  so every call looks for it again and falls back to the laptop's default output/input,
  logging which device it used.
- Speech is macOS `say` (`say -a "<device>" -r 170 text`; `say -a '?'` lists devices),
  started in the background: `Speaker.is_speaking()` tells when it has finished. On Windows
  `say_command` speaks through SAPI in PowerShell instead, on the default output.
- macOS resets that card's mic input volume to 0: `ensure_mic_volume()` sets it back to 1.0
  through CoreAudio (`kAudioDevicePropertyVolumeScalar`, input scope), with a small Swift
  program compiled once and cached.
- The mic is quiet, with a hum floor around 6 % of full scale: `condition()` removes the DC,
  high-passes the hum away and applies ~12x software gain.

Recording needs `sounddevice` (the `voice` extra); nothing here imports it until a `Mic`
is opened, so `reachy` works without it.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Iterator
from pathlib import Path

import numpy as np

log = logging.getLogger("reachy.audio")

ROBOT_CARD = "USB PnP"  # the first card (C-Media, kept dropping off USB): name substring
# Every card the robot may carry: name substring -> software mic gain. The second card shows
# up as "USB Audio Device" (1 in, 2 out, 48 kHz; mic input volume not reset to 0 by macOS); its
# gain is a first guess until a mic is tested on it.
ROBOT_CARDS = {"USB PnP": 12.0, "USB Audio Device": 1.0}


def _hints(hint) -> list[str]:
    if hint is None:
        return list(ROBOT_CARDS)
    return [hint] if isinstance(hint, str) else list(hint)


def card_gain(name: str) -> float:
    for h, g in ROBOT_CARDS.items():
        if h.lower() in name.lower():
            return g
    return 1.0
SAY_RATE = 170  # words per minute
STT_RATE = 16000  # what faster-whisper wants
MIC_GAIN = 12.0
HIGHPASS_HZ = 150.0  # mains hum (50/60 Hz) is cut ~20x, speech (>200 Hz) kept
HIGHPASS_STAGES = 3


# --- speaker ------------------------------------------------------------------------------
def list_say_devices(run=subprocess.run) -> list[str]:
    """Audio output names as `say -a '?'` prints them ("   73 MacBook Pro Speakers")."""
    if shutil.which("say") is None and run is subprocess.run:
        return []
    try:
        out = run(["say", "-a", "?"], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("could not list audio outputs: %s", e)
        return []
    names = []
    for line in out.splitlines():
        m = re.match(r"\s*\d+\s+(.+?)\s*$", line)
        if m:
            names.append(m.group(1))
    return names


def pick_say_device(names: list[str], hint=None) -> str | None:
    """The robot's card if it is plugged in, else None (= the Mac's default output)."""
    for h in _hints(hint):
        for n in names:
            if h.lower() in n.lower():
                return n
    return None


def say_command(text: str, device: str | None = None, rate: int = SAY_RATE, voice: str | None = None) -> list[str]:
    if sys.platform == "win32":
        return windows_say_command(text, rate, voice)
    cmd = ["say"]
    if device:
        cmd += ["-a", device]
    if voice:
        cmd += ["-v", voice]
    return cmd + ["-r", str(int(rate)), "--", text]


def windows_say_command(text: str, rate: int = SAY_RATE, voice: str | None = None) -> list[str]:
    """Windows has no `say`: the same speech through SAPI (`System.Speech`) in PowerShell.

    It always speaks on Windows' default output (make the robot's USB card the default there).
    The text and voice travel base64-encoded, so no quoting can break the command. SAPI's rate
    runs -10..10 with 0 near 180 words per minute; a voice that is not installed is ignored.
    """
    import base64

    sapi_rate = max(-10, min(10, round((int(rate) - 180) / 20)))

    def b64(v: str) -> str:
        return base64.b64encode(v.encode("utf-8")).decode("ascii")

    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$s.Rate = {sapi_rate}; "
        f"$v = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(voice or '')}')); "
        "if ($v) { try { $s.SelectVoice($v) } catch { } }; "
        f"$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{b64(text)}')))"
    )
    return ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-EncodedCommand", base64.b64encode(script.encode("utf-16-le")).decode("ascii")]


def _tts_program() -> str:
    return "powershell" if sys.platform == "win32" else "say"


class Speaker:
    """Text to speech with macOS `say` (SAPI on Windows), non-blocking.

        sp = Speaker()
        sp.speak("Hello!")          # returns at once
        while sp.is_speaking(): ...  # move the head meanwhile
        sp.wait()

    Each `speak` looks for the robot's card again. If `say` fails on that card (it fell off
    USB in between), the same text is said once more on the default output.
    """

    def __init__(self, rate: int = SAY_RATE, hint=None, popen=subprocess.Popen,
                 list_devices=list_say_devices):
        self.rate = rate
        self.hint = hint
        self._popen = popen
        self._list = list_devices
        self._proc = None
        self._text = ""
        self._device: str | None = None
        self._retried = False
        self._lock = threading.Lock()
        self.last_device: str | None = None  # the output the last `speak` used (None = default)

    @property
    def available(self) -> bool:
        return self._popen is not subprocess.Popen or shutil.which(_tts_program()) is not None

    def speak(self, text: str, block: bool = False) -> None:
        text = text.strip()
        if not text:
            return
        self.stop()
        device = pick_say_device(self._list(), self.hint)
        if device:
            log.info("speaking on %s", device)
        else:
            log.warning("robot speaker (%r) not found: speaking on the laptop's default output", self.hint)
        with self._lock:
            self._text, self._device, self._retried = text, device, False
            self._start(device)
        if block:
            self.wait()

    def _start(self, device: str | None) -> None:
        self.last_device = device
        if not self.available:
            log.warning("no `say` on this computer; would have said: %s", self._text)
            self._proc = None
            return
        self._proc = self._popen(say_command(self._text, device, self.rate),
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def is_speaking(self) -> bool:
        with self._lock:
            p = self._proc
            if p is None:
                return False
            code = p.poll()
            if code is None:
                return True
            self._proc = None
            if code != 0 and self._device and not self._retried:
                log.warning("`say` failed on %r (exit %s): falling back to the default output",
                            self._device, code)
                self._retried = True
                self._device = None
                self._start(None)
                return self._proc is not None
            return False

    def wait(self, poll: float = 0.05) -> None:
        while self.is_speaking():
            time.sleep(poll)

    def stop(self) -> None:
        with self._lock:
            p, self._proc = self._proc, None
        if p is not None and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=1)
            except subprocess.TimeoutExpired:
                p.kill()


# --- mic volume ---------------------------------------------------------------------------
_MICVOL_SWIFT = r"""
import CoreAudio
import Foundation
// usage: micvol [level 0..1] [device name substring]
let setTo: Float32? = CommandLine.arguments.count > 1 ? Float32(CommandLine.arguments[1]) : nil
let hint = CommandLine.arguments.count > 2 ? CommandLine.arguments[2] : "USB PnP"
var addr = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDevices, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
var size: UInt32 = 0
AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size)
var ids = [AudioObjectID](repeating: 0, count: Int(size) / 4)
AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size, &ids)
var found = false
for id in ids {
    var na = AudioObjectPropertyAddress(mSelector: kAudioObjectPropertyName, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
    var name: Unmanaged<CFString>?; var ns = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
    AudioObjectGetPropertyData(id, &na, 0, nil, &ns, &name)
    let n = name?.takeRetainedValue() as String? ?? ""
    if !n.contains(hint) { continue }
    for el: UInt32 in [0, 1] {
        var va = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyVolumeScalar, mScope: kAudioDevicePropertyScopeInput, mElement: el)
        if !AudioObjectHasProperty(id, &va) { continue }
        if let v = setTo { var vv = v; AudioObjectSetPropertyData(id, &va, 0, nil, 4, &vv) }
        var cur: Float32 = 0; var cs: UInt32 = 4
        AudioObjectGetPropertyData(id, &va, 0, nil, &cs, &cur)
        print("\(n) input element \(el): volume \(cur)")
        found = true
    }
}
exit(found ? 0 : 3)
"""


def _micvol_binary() -> list[str] | None:
    """Command that runs the Swift helper: a cached compiled binary, else `swift <file>`."""
    if shutil.which("swift") is None and shutil.which("swiftc") is None:
        return None
    tag = hashlib.sha1(_MICVOL_SWIFT.encode()).hexdigest()[:10]
    cache = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / "Library" / "Caches")) / "reachy"
    exe = cache / f"micvol-{tag}"
    if exe.exists():
        return [str(exe)]
    try:
        cache.mkdir(parents=True, exist_ok=True)
        src = cache / f"micvol-{tag}.swift"
        src.write_text(_MICVOL_SWIFT)
        if shutil.which("swiftc"):
            r = subprocess.run(["swiftc", "-O", str(src), "-o", str(exe)], capture_output=True, text=True,
                               timeout=180)
            if r.returncode == 0 and exe.exists():
                return [str(exe)]
            log.warning("swiftc failed (%s); running the script with `swift`", r.stderr.strip()[-200:])
        return ["swift", str(src)]
    except (OSError, subprocess.SubprocessError) as e:
        log.warning("could not build the mic-volume helper: %s", e)
        src = Path(tempfile.gettempdir()) / f"reachy-micvol-{tag}.swift"
        src.write_text(_MICVOL_SWIFT)
        return ["swift", str(src)]


def ensure_mic_volume(level: float = 1.0, hint=None, run=subprocess.run) -> bool:
    """Set the robot card's mic input volume (macOS resets the old card's to 0). True when set."""
    cmd = _micvol_binary()
    if cmd is None:
        log.warning("no Swift toolchain: cannot set the mic volume (macOS only)")
        return False
    for h in _hints(hint):
        try:
            r = run(cmd + [f"{float(level):.3f}", h], capture_output=True, text=True, timeout=180)
        except (OSError, subprocess.SubprocessError) as e:
            log.warning("mic volume helper failed: %s", e)
            return False
        if r.returncode == 0:
            log.info("mic volume: %s", r.stdout.strip().replace("\n", "; "))
            return True
    log.warning("mic volume not set: no robot sound card input found (%s)", ", ".join(_hints(hint)))
    return False


# --- signal conditioning ------------------------------------------------------------------
class Conditioner:
    """DC removal + 3rd-order high-pass (three one-pole stages) + gain + clip, block by block.

    Keeps its filter state between blocks, so a stream can be fed in pieces.
    """

    def __init__(self, fs: float = STT_RATE, gain: float = MIC_GAIN, highpass_hz: float = HIGHPASS_HZ):
        self.gain = gain
        rc = 1.0 / (2 * np.pi * highpass_hz)
        self.a = rc / (rc + 1.0 / fs)
        self._x = [0.0] * HIGHPASS_STAGES  # previous input of each stage
        self._y = [0.0] * HIGHPASS_STAGES  # previous output of each stage

    def __call__(self, x: np.ndarray) -> np.ndarray:
        a = self.a
        v = np.asarray(x, dtype=np.float64).ravel().tolist()
        for s in range(HIGHPASS_STAGES):
            px, py = self._x[s], self._y[s]
            out = [0.0] * len(v)
            for i, xi in enumerate(v):
                py = a * (py + xi - px)
                px = xi
                out[i] = py
            self._x[s], self._y[s] = px, py
            v = out
        return np.clip(np.asarray(v) * self.gain, -1.0, 1.0).astype(np.float32)


def condition(x: np.ndarray, fs: float = STT_RATE, gain: float = MIC_GAIN,
              highpass_hz: float = HIGHPASS_HZ) -> np.ndarray:
    """One-shot version of `Conditioner` for a whole recording."""
    x = np.asarray(x, dtype=np.float64).ravel()
    return Conditioner(fs, gain, highpass_hz)(x - (x.mean() if x.size else 0.0))


def resample(x: np.ndarray, fs_in: float, fs_out: float = STT_RATE) -> np.ndarray:
    """Linear-interpolation resampler (good enough for speech recognition)."""
    x = np.asarray(x, dtype=np.float32).ravel()
    if fs_in == fs_out or x.size == 0:
        return x
    n = int(round(x.size * fs_out / fs_in))
    t = np.arange(n) * (fs_in / fs_out)
    return np.interp(t, np.arange(x.size), x).astype(np.float32)


# --- mic ----------------------------------------------------------------------------------
def pick_device(devices: list[dict], kind: str, hint=None) -> int | None:
    """Index of the robot's card for `kind` ("input" or "output"), else None (= default).

    `devices` is `sounddevice.query_devices()` (a list of dicts with name and channel counts).
    """
    key = f"max_{kind}_channels"
    for h in _hints(hint):
        for i, d in enumerate(devices):
            if h.lower() in str(d.get("name", "")).lower() and d.get(key, 0) > 0:
                return i
    return None


def describe_device(devices: list[dict], index: int | None, kind: str) -> str:
    if index is None:
        return f"the laptop's default {kind}"
    return f"{devices[index]['name']} (#{index})"


class Mic:
    """The microphone, as a stream of conditioned 16 kHz float32 blocks.

        with Mic() as mic:
            for block in mic.blocks(): ...

    Opens the robot's card if present, else the default input. Needs `sounddevice`.
    `gain` defaults to 12x on the robot's card and 1x on any other mic.
    """

    def __init__(self, hint=None, block_s: float = 0.03, gain: float | None = None,
                 highpass_hz: float = HIGHPASS_HZ, device: int | str | None = None):
        import queue

        import sounddevice as sd  # the `voice` extra

        self._sd = sd
        devices = list(sd.query_devices())
        idx = device if device is not None else pick_device(devices, "input", hint)
        info = sd.query_devices(idx, "input")
        self.device = idx
        self.name = info["name"]
        self.fs = float(info["default_samplerate"])
        self.on_robot = idx is not None
        if idx is None:
            log.warning("robot's mic (%r) not found: listening on the laptop's default input, %s", hint, self.name)
        else:
            log.info("listening on %s at %.0f Hz", self.name, self.fs)
        self.block_s = block_s
        if gain is None:  # each robot card has its own gain (the old one needed 12x); a laptop mic 1x
            gain = card_gain(self.name) if self.on_robot else 1.0
        self.gain = gain
        self._cond = Conditioner(STT_RATE, gain, highpass_hz)
        self._q: queue.Queue = queue.Queue()
        self._muted = threading.Event()
        self._stream = sd.InputStream(device=idx, channels=1, samplerate=self.fs, dtype="float32",
                                      blocksize=int(self.fs * block_s), callback=self._cb)

    def _cb(self, indata, frames, t, status) -> None:
        if status:
            log.debug("mic: %s", status)
        if not self._muted.is_set():
            self._q.put(indata[:, 0].copy())

    def __enter__(self) -> "Mic":
        self._stream.start()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        try:
            self._stream.stop()
            self._stream.close()
        except Exception:  # device already gone
            pass

    def mute(self, on: bool = True) -> None:
        """Drop input (while the robot itself is talking) and forget what was queued."""
        if on:
            self._muted.set()
        else:
            self.flush()
            self._muted.clear()

    def flush(self) -> None:
        while not self._q.empty():
            self._q.get_nowait()

    def blocks(self, timeout: float = 1.0) -> Iterator[np.ndarray]:
        import queue

        while True:
            try:
                raw = self._q.get(timeout=timeout)
            except queue.Empty:
                yield np.zeros(0, np.float32)
                continue
            yield self._cond(resample(raw, self.fs, STT_RATE))


def default_output_note() -> str:
    """One line saying which output `say` would use now (for status prints)."""
    dev = pick_say_device(list_say_devices())
    return f"speaker: {dev}" if dev else "speaker: laptop default (robot's USB card not found)"


def say(text: str, block: bool = False, voice: str | None = None) -> None:
    """Speak on the robot's sound card (or the laptop if it is unplugged). For the dashboard.

    Goes through the process's `AudioHub`, so it waits its turn behind a move's sound or the
    power probe instead of talking over them.
    """
    from .audiohub import default_hub

    hub = default_hub()
    if block:
        hub.say(text, voice=voice)
        return

    def go():
        try:
            hub.say(text, voice=voice)
        except Exception:
            log.exception("say failed")

    threading.Thread(target=go, name="say", daemon=True).start()
