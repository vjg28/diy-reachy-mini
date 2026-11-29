"""Is the robot's 5 V switch on? A 19 kHz tone on its speaker, listened for on its mic.

The sound card runs on USB power, the speaker's amplifier on the robot's 5 V. So: play a short
tone (inaudible to most adults) and look for it in the mic's spectrum. Heard = power on.

    mon = PowerMonitor(default_hub(), on_change=lambda old, new: ...)
    mon.start()          # probes every ~20 s while the robot and the speaker are idle
    mon.state            # "on" | "off" | "unknown"

Each probe is classified (`classify`) as on, off or unknown. Unknown covers every probe that
measured nothing trustworthy: an exception, a short or empty recording, an all-zero or
near-silent one (the mic stream broke), a ratio of 0, or a ratio between `AMBIGUOUS` and the
threshold. Unknown probes never count toward a state change, and repeated failures reopen the
hub's streams.

Going on is quick: `agree` (2) on probes in a row. Going off needs strong evidence (on V1
a failed probe used to read as off and the robot was put to sleep between moves): at least
`off_agree` (3) consecutive valid off probes spanning `off_span` (60 s), and while the robot is
awake also no move in the last `move_quiet` (60 s) and no speech or move sound in the last
`sound_quiet` (10 s). Probes are skipped (neither on nor off) while a move or the speaker is busy,
and for `settle` (5 s) after either finishes.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable

import numpy as np

log = logging.getLogger("reachy.power")

TONE_HZ = 19000.0  # option "#4": 80-137x with power on; still faintly audible to the owner (parked)
TONE_AMP = 0.1
TONE_S = 0.25
TONE_FS = 48000
BAND_HZ = 60.0  # the tone band is TONE_HZ +- this
WINDOW_S = 0.15  # band_ratio's sliding analysis window ...
STEP_S = 0.05  # ... and its step
# peak/median ratio that counts as "heard": power OFF reads 2-5x, ON thousands (measured)
THRESHOLD = 30.0  # on: 80-137x at 19 kHz amp 0.1; off: up to ~9x
AGREE = 2
INTERVAL_S = 20.0
CONFIRM_S = 1.0


def tone(freq: float = TONE_HZ, seconds: float = TONE_S, amp: float = TONE_AMP, fs: int = TONE_FS,
         fade_s: float = 0.06) -> np.ndarray:
    """A sine with short raised-cosine fades (no click at either end)."""
    n = int(round(seconds * fs))
    t = np.arange(n) / fs
    x = amp * np.sin(2 * np.pi * freq * t)
    k = min(int(fade_s * fs), n // 2)
    if k:
        ramp = 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
        x[:k] *= ramp
        x[-k:] *= ramp[::-1]
    return x.astype(np.float32)


def band_ratio(x: np.ndarray, fs: float, freq: float = TONE_HZ, half: float = BAND_HZ,
               context: float = 600.0, window_s: float = WINDOW_S, step_s: float = STEP_S) -> float:
    """How strongly `freq` stands out in a recording: the best of a sliding-window search.

    For each `window_s` window (every `step_s`), the peak spectral magnitude in freq +- half
    over the median magnitude in freq +- context; the maximum over all windows. The search is
    needed because the speaker-to-mic latency varies: a fixed window can miss the tone entirely
    (measured: a fixed window read 2-6x with power ON; the search reads ~4600x ON and
    2-5x OFF). Returns 0 when the recording is too short or its rate cannot carry `freq`.
    """
    x = np.asarray(x, np.float64).ravel()
    n = int(round(window_s * fs))
    if x.size < 256 or fs / 2 <= freq + context:
        return 0.0
    n = min(n, x.size)
    step = max(1, int(round(step_s * fs)))
    f = np.fft.rfftfreq(n, 1.0 / fs)
    band = (f >= freq - half) & (f <= freq + half)
    ctx = (f >= freq - context) & (f <= freq + context)
    win = np.hanning(n)
    best = 0.0
    for start in range(0, x.size - n + 1, step):
        seg = x[start:start + n]
        spec = np.abs(np.fft.rfft((seg - seg.mean()) * win))
        best = max(best, float(spec[band].max() / (np.median(spec[ctx]) + 1e-12)))
    return best


AMBIGUOUS = 10.0  # ratios between this and the threshold are neither on nor off
MIN_RECORDING_S = TONE_S  # a recording shorter than the tone cannot hold it
SILENT_PEAK = 1e-6  # a recording whose peak is below this is a dead stream, not a quiet room
OFF_AGREE = 3
OFF_SPAN_S = 60.0
MOVE_QUIET_S = 60.0
SOUND_QUIET_S = 10.0
SETTLE_S = 5.0
FAIL_WAIT_S = 5.0
REOPEN_AFTER = 3  # consecutive failed probes before the hub's streams are reopened
HISTORY = 10


def classify(rec, fs, threshold: float = THRESHOLD, ambiguous: float = AMBIGUOUS
             ) -> tuple[str, float | None, str | None]:
    """One recording -> (result, ratio, why): result "on" | "off" | "unknown".

    `why` says why a probe is unknown ("empty", "short", "silent", "no window", "ambiguous", ...);
    None for a valid on/off.
    """
    try:
        x = np.asarray(rec, np.float64).ravel()
        fs = float(fs)
    except Exception as e:
        return "unknown", None, f"bad recording: {e}"
    if x.size == 0:
        return "unknown", None, "empty recording"
    if not np.all(np.isfinite(x)):
        return "unknown", None, "non-finite samples"
    if fs <= 0 or x.size < MIN_RECORDING_S * fs:
        return "unknown", None, f"short recording ({x.size} samples)"
    if float(np.max(np.abs(x))) < SILENT_PEAK:
        return "unknown", None, "silent recording (mic stream broken?)"
    ratio = band_ratio(x, fs)
    if not ratio > 0.0:
        return "unknown", ratio, "no window analysed"
    if ratio >= threshold:
        return "on", ratio, None
    if ratio >= ambiguous:
        return "unknown", ratio, "ambiguous"
    return "off", ratio, None


class PowerMonitor:
    """Probes the power with the tone and keeps a debounced on/off/unknown state.

    `hub` needs `speaker_busy` and `play_and_record(data, fs) -> (samples, fs)` (raising
    `SpeakerBusy` if the speaker is taken): an `AudioHub`, or a fake in tests. Optional on the hub:
    `speaker_idle_s()` (seconds since speech or a sound last used the speaker) and `reopen()`.
    `on_change(old, new)` runs on the probing thread after each state change.

    The app sets `robot_busy()` (a move or behaviour runs), `move_idle_s()` (seconds since the
    last one ended; 0 while one runs) and `robot_awake()`; without them the robot counts as idle
    and asleep. All durations are measured with `clock`.
    """

    def __init__(self, hub, on_change: Callable[[str, str], None] | None = None,
                 interval: float = INTERVAL_S, confirm_after: float = CONFIRM_S,
                 threshold: float = THRESHOLD, agree: int = AGREE, clock: Callable[[], float] = time.time,
                 ambiguous: float = AMBIGUOUS, off_agree: int = OFF_AGREE, off_span: float = OFF_SPAN_S,
                 move_quiet: float = MOVE_QUIET_S, sound_quiet: float = SOUND_QUIET_S,
                 settle: float = SETTLE_S, reopen_after: int = REOPEN_AFTER):
        self.hub = hub
        self.on_change = on_change
        self.on_probe: Callable[[str], None] | None = None  # after every counted probe, with the state
        self.robot_busy: Callable[[], bool] = lambda: False
        self.move_idle_s: Callable[[], float] = lambda: float("inf")
        self.robot_awake: Callable[[], bool] = lambda: False
        self.interval = interval
        self.confirm_after = confirm_after
        self.threshold = threshold
        self.ambiguous = ambiguous
        self.agree = agree
        self.off_agree = off_agree
        self.off_span = off_span
        self.move_quiet = move_quiet
        self.sound_quiet = sound_quiet
        self.settle = settle
        self.reopen_after = reopen_after
        self._clock = clock
        self.state = "unknown"
        self.checked_at: float | None = None
        self.last_ratio: float | None = None
        self.last_result: str | None = None  # the last probe's on | off | unknown
        self.skipped = 0  # probes skipped (busy), ever
        self.failures = 0  # failed probes in a row
        self.reopens = 0
        self.history: deque[dict] = deque(maxlen=HISTORY)
        self._on_count = 0  # valid on probes in a row (while the state is not on)
        self._off_run: list[tuple[float, float]] = []  # consecutive valid off probes: (at, ratio)
        self._probe_lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._tone = tone()

    # --- activity -------------------------------------------------------------------------
    def _call(self, fn, default):
        try:
            return fn()
        except Exception:
            log.exception("power monitor: activity check failed")
            return default

    def _sound_idle_s(self) -> float:
        fn = getattr(self.hub, "speaker_idle_s", None)
        return float(self._call(fn, 0.0)) if callable(fn) else float("inf")

    def busy_reason(self) -> str | None:
        """Why a probe would be skipped now (a move, the speaker, or just after one), else None."""
        if self._call(self.robot_busy, True):
            return "robot busy"
        if getattr(self.hub, "speaker_busy", False):
            return "speaker busy"
        if float(self._call(self.move_idle_s, 0.0)) < self.settle:
            return "move just ended"
        if self._sound_idle_s() < self.settle:
            return "sound just ended"
        return None

    def quiet_for_off(self) -> str | None:
        """Why an awake robot must not be declared off yet (recent move or sound), else None."""
        if not self._call(self.robot_awake, True):
            return None
        if self._call(self.robot_busy, True):
            return "robot busy"
        if float(self._call(self.move_idle_s, 0.0)) < self.move_quiet:
            return "a move ran in the last %.0f s" % self.move_quiet
        if getattr(self.hub, "speaker_busy", False) or self._sound_idle_s() < self.sound_quiet:
            return "speech or a sound played in the last %.0f s" % self.sound_quiet
        return None

    # --- one probe ----------------------------------------------------------------------
    def probe(self) -> tuple[str, float | None, str | None] | None:
        """Play the tone once: (result, ratio, why) as `classify`, or None if skipped (busy)."""
        from .audiohub import MicUnavailable, SpeakerBusy

        if self.busy_reason() is not None:
            return None
        try:
            rec, fs = self.hub.play_and_record(self._tone, TONE_FS)
        except SpeakerBusy:
            return None
        except MicUnavailable as e:
            log.warning("power probe: %s", e)
            return "unknown", None, f"no mic: {e}"
        except Exception as e:  # the card fell off USB, PortAudio hiccup: unknown, never off
            log.warning("power probe failed: %s", e)
            return "unknown", None, f"error: {e}"
        return classify(rec, fs, self.threshold, self.ambiguous)

    def observe(self, result: str, ratio: float | None = None, at: float | None = None) -> str:
        """Count one probe result ("on" | "off" | "unknown", or a bool = heard)."""
        if isinstance(result, bool):
            result = "on" if result else "off"
        at = self._clock() if at is None else at
        if result == "on":
            self._off_run.clear()
            if self.state == "on":
                self._on_count = 0
            else:
                self._on_count += 1
                if self._on_count >= self.agree:
                    self._change("on", "%d probes heard the tone (ratio %s)" % (self._on_count, _fmt(ratio)))
        elif result == "off":
            self._on_count = 0
            if self.state == "off":
                self._off_run.clear()
            else:
                self._off_run.append((at, float(ratio or 0.0)))
                del self._off_run[:-50]
                self._maybe_off()
        return self.state

    def _maybe_off(self) -> None:
        run = self._off_run
        if len(run) < self.off_agree or run[-1][0] - run[0][0] < self.off_span:
            return
        why = self.quiet_for_off()
        if why is not None:
            log.info("power: %d off probes over %.0f s, but not yet: %s", len(run), run[-1][0] - run[0][0], why)
            return
        ratios = ", ".join(_fmt(r) for _, r in run)
        self._change("off", "%d off probes over %.0f s, ratios [%s]" % (len(run), run[-1][0] - run[0][0], ratios))

    def _change(self, new: str, why: str) -> None:
        old, self.state = self.state, new
        self._on_count = 0
        self._off_run.clear()
        recent = ", ".join(f"{h['result']}:{_fmt(h['ratio'])}" for h in self.history)
        log.info("power: %s -> %s (%s; recent probes: %s)", old, new, why, recent)
        if self.on_change is not None:
            try:
                self.on_change(old, new)
            except Exception:
                log.exception("power change handler failed")

    def check(self) -> float | None:
        """Probe once and count it. Returns the ratio (None if skipped or nothing measured)."""
        with self._probe_lock:
            res = self.probe()
            if res is None:
                self.skipped += 1
                return None
            result, ratio, why = res
            now = self._clock()
            self.checked_at = now
            self.last_ratio = ratio
            self.last_result = result
            failed = why is not None and why != "ambiguous"
            self.history.append({"at": now, "ratio": None if ratio is None else round(float(ratio), 1),
                                 "result": result, "failed": failed, **({"why": why} if why else {})})
            if failed:
                self.failures += 1
                log.warning("power probe unknown: %s (%d in a row)", why, self.failures)
                if self.failures % self.reopen_after == 0:
                    self._reopen()
            else:
                self.failures = 0
            state = self.observe(result, ratio, now)
        if self.on_probe is not None:
            try:
                self.on_probe(state)
            except Exception:
                log.exception("power probe handler failed")
        return ratio

    def _reopen(self) -> None:
        fn = getattr(self.hub, "reopen", None)
        if not callable(fn):
            return
        log.warning("power probes keep failing: reopening the sound card's streams")
        self.reopens += 1
        try:
            fn()
        except Exception as e:
            log.warning("could not reopen the sound card: %s", e)

    @property
    def unconfirmed(self) -> bool:
        """A probe disagreed with the state and waits for more to confirm it."""
        return self._on_count > 0 or bool(self._off_run)

    def snapshot(self) -> dict:
        """For `/api/dev`."""
        return {"state": self.state,
                "ratio": None if self.last_ratio is None else round(self.last_ratio, 1),
                "result": self.last_result, "at": self.checked_at, "threshold": self.threshold,
                "ambiguous_below": self.ambiguous, "pending_on": self._on_count,
                "pending_off": len(self._off_run), "failures_in_a_row": self.failures,
                "skipped": self.skipped, "reopens": self.reopens, "history": list(self.history)}

    def check_now(self, max_probes: int | None = None, gap: float = 0.3) -> dict:
        """Probe until the state is settled (at most `agree` probes); for `POST /api/power/check`.

        Going off takes probes over a minute, so one call can only start that count."""
        ratio, skipped = None, False
        for i in range(max_probes or self.agree):
            if self.busy_reason() is not None:
                skipped = True
                break
            r = self.check()
            ratio = r if r is not None else ratio
            if self._on_count == 0:
                break
            time.sleep(gap)
        return {"power": self.state, "ratio": None if ratio is None else round(ratio, 1),
                "checked_at": self.checked_at, "skipped": skipped}

    # --- the background loop ------------------------------------------------------------
    def start(self) -> "PowerMonitor":
        if self._thread is None or not self._thread.is_alive():
            self._stop.clear()
            self._thread = threading.Thread(target=self._loop, name="power-monitor", daemon=True)
            self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout=2)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def next_wait(self, ratio: float | None, skipped: bool) -> float:
        if skipped:
            return self.confirm_after  # busy: look again soon (no tone is played)
        if self.failures:
            return FAIL_WAIT_S
        if self._on_count > 0:
            return self.confirm_after
        if self.state == "unknown" and not self._off_run:
            return self.confirm_after
        return self.interval  # settled, or an off count in progress (it needs a minute anyway)

    def _loop(self) -> None:
        while not self._stop.is_set():
            n = self.skipped
            try:
                r = self.check()
            except Exception:
                log.exception("power probe crashed")
                r = None
            self._stop.wait(self.next_wait(r, self.skipped != n))


def _fmt(r) -> str:
    return "-" if r is None else "%.1f" % r


__all__ = ["PowerMonitor", "band_ratio", "classify", "tone", "TONE_HZ", "THRESHOLD", "AMBIGUOUS"]
