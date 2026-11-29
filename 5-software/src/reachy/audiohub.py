"""One owner for the robot's sound card: a shared mic stream and a serialized speaker.

    hub = default_hub()
    sub = hub.subscribe()              # raw mic blocks at hub.fs (48 kHz on the robot's card)
    block = sub.get(timeout=1.0)
    hub.say("Hello!", voice="Samantha") # blocks until said; waits its turn for the speaker
    hub.play(samples, 48000)            # a sound file's samples, same queue
    rec, fs = hub.play_and_record(tone, 48000)  # the power probe

Why: the mic can only be opened sensibly once (each `InputStream` on the same card costs a
USB stream and drifts), and three things want the speaker (speech, the moves' sounds and the
power probe's 17 kHz tone). The hub opens one input stream and fans every block out to its
subscribers, and runs one speaker job at a time behind a lock, so they never talk over each
other and the power probe can tell when the speaker is busy.

`MicStream` turns a subscription into what speech code wants: 16 kHz conditioned float32
(anti-aliased first, so the probe's 17 kHz tone never folds down into the speech band).
`HubSpeaker` is `audio.Speaker`'s interface on top of the hub (for `voice.speak`).

Needs `sounddevice` (the `voice` or `moves` extra) only once the mic or a sound is used.
"""

from __future__ import annotations

import logging
import queue
import subprocess
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager

import numpy as np

from . import audio

log = logging.getLogger("reachy.audiohub")


class SpeakerBusy(RuntimeError):
    """The speaker is in use (and the caller did not want to wait)."""


class MicUnavailable(RuntimeError):
    """No microphone could be opened (no sounddevice, or no input device)."""


# --- resampling ---------------------------------------------------------------------------
class Downsampler:
    """Streaming low-pass + resample (e.g. 48 kHz -> 16 kHz), keeping state between blocks.

    A windowed-sinc FIR (Blackman, cutoff 0.45 x the output rate) removes everything the output
    rate cannot carry before samples are picked, so a 17 kHz tone does not alias to 1 kHz.
    """

    def __init__(self, fs_in: float, fs_out: float = audio.STT_RATE, taps: int = 97):
        self.fs_in, self.fs_out = float(fs_in), float(fs_out)
        self.ratio = self.fs_in / self.fs_out
        self.passthrough = abs(self.ratio - 1.0) < 1e-9
        n = np.arange(taps) - (taps - 1) / 2
        cutoff = 0.45 * min(self.fs_out, self.fs_in) / self.fs_in  # cycles per input sample
        h = 2 * cutoff * np.sinc(2 * cutoff * n) * np.blackman(taps)
        self.h = h / h.sum()
        self._hist = np.zeros(taps - 1)
        self._t = 0.0  # position of the next output sample, in input samples from the block start

    def __call__(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, np.float64).ravel()
        if self.passthrough or x.size == 0:
            return x.astype(np.float32)
        buf = np.concatenate([self._hist, x])
        y = np.convolve(buf, self.h, mode="valid")  # one filtered sample per input sample
        self._hist = buf[-(self.h.size - 1):]
        pos = np.arange(self._t, y.size, self.ratio)
        out = np.interp(pos, np.arange(y.size), y) if pos.size else np.zeros(0)
        self._t = (pos[-1] + self.ratio - y.size) if pos.size else self._t - y.size
        return out.astype(np.float32)


# --- the mic --------------------------------------------------------------------------------
class Subscription:
    """One listener's queue of raw mic blocks (float32 mono at `fs`)."""

    def __init__(self, hub: "AudioHub", fs: float, max_s: float = 5.0, block_s: float = 0.02):
        self.hub = hub
        self.fs = fs
        self._q: queue.Queue = queue.Queue(maxsize=max(4, int(max_s / block_s)))
        self.closed = False

    def _put(self, block: np.ndarray) -> None:
        try:
            self._q.put_nowait(block)
        except queue.Full:  # a slow reader: drop its oldest block, keep the newest
            try:
                self._q.get_nowait()
            except queue.Empty:
                pass
            try:
                self._q.put_nowait(block)
            except queue.Full:
                pass

    def get(self, timeout: float = 1.0) -> np.ndarray | None:
        """The next block, or None if none came within `timeout`."""
        try:
            return self._q.get(timeout=timeout)
        except queue.Empty:
            self.hub._watchdog()
            return None

    def drain(self) -> np.ndarray:
        """Everything queued so far, as one array."""
        out = []
        while True:
            try:
                out.append(self._q.get_nowait())
            except queue.Empty:
                break
        return np.concatenate(out) if out else np.zeros(0, np.float32)

    def flush(self) -> None:
        self.drain()

    def close(self) -> None:
        if not self.closed:
            self.closed = True
            self.hub._unsubscribe(self)

    def __enter__(self) -> "Subscription":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class MicStream:
    """A subscription as speech code wants it: 16 kHz, conditioned (high-pass + card gain)."""

    def __init__(self, hub: "AudioHub", gain: float | None = None, fs_out: int = audio.STT_RATE):
        self.sub = hub.subscribe()
        self.fs = fs_out
        self.name = hub.mic_name
        self.on_robot = hub.mic_on_robot
        if gain is None:
            gain = audio.card_gain(self.name) if self.on_robot else 1.0
        self._down = Downsampler(self.sub.fs, fs_out)
        self._cond = audio.Conditioner(fs_out, gain)

    def read(self, timeout: float = 1.0) -> np.ndarray:
        """The next conditioned block (empty if the mic gave nothing within `timeout`)."""
        raw = self.sub.get(timeout)
        if raw is None:
            return np.zeros(0, np.float32)
        return self._cond(self._down(raw))

    def flush(self) -> None:
        self.sub.flush()

    def close(self) -> None:
        self.sub.close()


# --- the hub ------------------------------------------------------------------------------
class AudioHub:
    """The robot's sound card, shared: one mic stream fanned out, one speaker job at a time.

    `sd` is the sounddevice module (injectable for tests); `hint` picks the card by name.
    """

    def __init__(self, hint=None, sd=None, block_s: float = 0.02, popen=subprocess.Popen,
                 list_say_devices: Callable[[], list[str]] = audio.list_say_devices):
        self.hint = hint
        self._sd = sd
        self.block_s = block_s
        self._popen = popen
        self._list_say = list_say_devices
        self._lock = threading.Lock()  # guards the stream and the subscriber list
        self._subs: list[Subscription] = []
        self._stream = None
        self.fs: float | None = None
        self.mic_name = ""
        self.mic_on_robot = False
        self._last_block = 0.0
        self._speaker = threading.Lock()  # one speaker job at a time (released from any thread)
        self.speaker_owner: str | None = None
        self._speaker_released = float("-inf")  # monotonic time speech or a sound last let go
        self.output_name: str | None = None  # the last output used (sounddevice or `say -a`)

    # --- sounddevice --------------------------------------------------------------------
    def _sounddevice(self):
        if self._sd is None:
            try:
                import sounddevice as sd  # the `voice` / `moves` extra
            except (ImportError, OSError) as e:
                raise MicUnavailable(f"sound needs the sounddevice package ({e})") from e
            self._sd = sd
        return self._sd

    # --- mic ----------------------------------------------------------------------------
    def _open_stream(self) -> None:
        sd = self._sounddevice()
        devices = list(sd.query_devices())
        idx = audio.pick_device(devices, "input", self.hint)
        try:
            info = sd.query_devices(idx, "input")
        except Exception as e:
            raise MicUnavailable(f"no microphone: {e}") from e
        self.mic_name = str(info["name"])
        self.mic_on_robot = idx is not None
        self.fs = float(info["default_samplerate"])
        if idx is None:
            log.warning("robot's mic not found: listening on the laptop's default input, %s", self.mic_name)
        stream = sd.InputStream(device=idx, channels=1, samplerate=self.fs, dtype="float32",
                                blocksize=int(self.fs * self.block_s), callback=self._callback)
        stream.start()
        self._stream = stream
        self._last_block = time.monotonic()
        log.info("mic open: %s at %.0f Hz", self.mic_name, self.fs)
        if self.mic_on_robot:
            self._start_mic_volume_keeper()

    # macOS resets the robot card's mic input volume (one card dropped to 33%, which made
    # speech ~12x too quiet for voice activity and wake-on-name). Set it to 100% now and every
    # minute; the helper is a compiled binary, so this costs little.
    MIC_VOLUME_EVERY_S = 60.0

    def _start_mic_volume_keeper(self) -> None:
        if getattr(self, "_volume_keeper", None) is not None and self._volume_keeper.is_alive():
            return
        hint = self.mic_name

        def keep():
            while True:
                try:
                    audio.ensure_mic_volume(1.0, hint=hint)
                except Exception as e:  # never let this take the mic down
                    log.debug("mic volume keeper: %s", e)
                time.sleep(self.MIC_VOLUME_EVERY_S)

        self._volume_keeper = threading.Thread(target=keep, name="mic-volume", daemon=True)
        self._volume_keeper.start()

    def _callback(self, indata, frames, t, status) -> None:
        if status:
            log.debug("mic: %s", status)
        block = np.array(indata[:, 0], dtype=np.float32)
        self._last_block = time.monotonic()
        for s in list(self._subs):
            s._put(block)

    def subscribe(self) -> Subscription:
        """A new listener. Opens the mic on first use; raises MicUnavailable without one."""
        with self._lock:
            if self._stream is None:
                self._open_stream()
            sub = Subscription(self, self.fs, block_s=self.block_s)
            self._subs.append(sub)
            return sub

    def _unsubscribe(self, sub: Subscription) -> None:
        with self._lock:
            if sub in self._subs:
                self._subs.remove(sub)

    def reopen(self) -> None:
        """Close the mic stream and the output, then reopen the mic if anyone listens.

        The power monitor calls this when its probes keep failing (a stream that stopped
        delivering blocks, a PortAudio error)."""
        with self._lock:
            self._close_stream()
            try:
                self._sounddevice().stop()
            except Exception:
                pass
            if self._subs:
                try:
                    self._open_stream()
                    for s in self._subs:
                        s.fs = self.fs
                except Exception as e:
                    log.warning("could not reopen the mic: %s", e)
            log.info("sound card streams reopened")

    @property
    def listeners(self) -> int:
        return len(self._subs)

    def _watchdog(self) -> None:
        """No mic data for a while (card fell off USB): reopen the stream."""
        if self._stream is None or time.monotonic() - self._last_block < 3.0:
            return
        with self._lock:
            if time.monotonic() - self._last_block < 3.0:
                return
            log.warning("mic stream went quiet: reopening it")
            self._close_stream()
            try:
                self._open_stream()
                for s in self._subs:
                    s.fs = self.fs
            except Exception as e:
                log.warning("could not reopen the mic: %s", e)
                self._last_block = time.monotonic()  # try again in a few seconds

    def _close_stream(self) -> None:
        st, self._stream = self._stream, None
        if st is not None:
            try:
                st.stop()
                st.close()
            except Exception:
                pass

    def close(self) -> None:
        with self._lock:
            self._close_stream()
            self._subs.clear()

    # --- speaker ------------------------------------------------------------------------
    @property
    def speaker_busy(self) -> bool:
        return self._speaker.locked()

    @contextmanager
    def speaker(self, who: str, timeout: float | None = None):
        """Hold the speaker for one job. timeout None waits for it; 0 fails at once (SpeakerBusy)."""
        if timeout is None:
            ok = self._speaker.acquire()
        elif timeout <= 0:
            ok = self._speaker.acquire(blocking=False)
        else:
            ok = self._speaker.acquire(timeout=timeout)
        if not ok:
            raise SpeakerBusy(self.speaker_owner or "speaker")
        self.speaker_owner = who
        try:
            yield
        finally:
            self.speaker_owner = None
            if who != "power probe":
                self._speaker_released = time.monotonic()
            self._speaker.release()

    def speaker_idle_s(self) -> float:
        """Seconds since speech or a sound last used the speaker (0 while they do; the power
        probe's own tone does not count)."""
        if self.speaker_busy and self.speaker_owner != "power probe":
            return 0.0
        return time.monotonic() - self._speaker_released

    def _output_device(self):
        sd = self._sounddevice()
        devices = list(sd.query_devices())
        idx = audio.pick_device(devices, "output", self.hint)
        try:
            self.output_name = str(sd.query_devices(idx, "output")["name"])
        except Exception:
            self.output_name = None
        return idx

    def _play_raw(self, data: np.ndarray, fs: float, stop: threading.Event | None = None) -> None:
        sd = self._sounddevice()
        dev = self._output_device()
        data = np.asarray(data, np.float32)
        if data.ndim == 1:  # mono: send it to both channels (the speaker may be on either)
            try:
                if int(sd.query_devices(dev, "output")["max_output_channels"]) >= 2:
                    data = np.stack([data, data], axis=1)
            except Exception:
                pass
        sd.play(data, int(fs), device=dev)
        end = time.monotonic() + len(data) / float(fs) + 1.0
        try:
            while time.monotonic() < end:
                if stop is not None and stop.is_set():
                    break
                st = sd.get_stream()
                if not st.active:
                    break
                time.sleep(0.02)
        finally:
            sd.stop()

    def play(self, data: np.ndarray, fs: float, stop: threading.Event | None = None,
             timeout: float | None = None, who: str = "sound") -> None:
        """Play samples on the robot's card (blocking), after any speaker job before it."""
        with self.speaker(who, timeout):
            self._play_raw(data, fs, stop)

    def play_and_record(self, data: np.ndarray, fs: float, extra_s: float = 0.2,
                        timeout: float | None = 0, who: str = "power probe") -> tuple[np.ndarray, float]:
        """Play `data` and return what the mic heard meanwhile (+ `extra_s`), at the mic's rate.

        Raises SpeakerBusy at once (by default) if the speaker is in use.
        """
        with self.speaker(who, timeout):
            sub = self.subscribe()
            try:
                self._watchdog()  # a mic stream that stopped delivering is reopened first
                sub.flush()
                time.sleep(0.1)  # some silence before the tone (the analysis searches for it)
                self._play_raw(data, fs)
                time.sleep(extra_s)
                return sub.drain(), sub.fs
            finally:
                sub.close()

    def say(self, text: str, voice: str | None = None, rate: int = audio.SAY_RATE,
            stop: threading.Event | None = None, timeout: float | None = None) -> None:
        """Speak with macOS `say` on the robot's card (blocking); the default output if it fails."""
        text = text.strip()
        if not text:
            return
        with self.speaker("speech", timeout):
            device = audio.pick_say_device(self._list_say(), self.hint)
            for dev in ([device, None] if device else [None]):
                self.output_name = dev or "default output"
                try:
                    proc = self._popen(audio.say_command(text, dev, rate, voice=voice),
                                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                except OSError as e:
                    log.warning("no `say` on this computer (%s); would have said: %s", e, text)
                    return
                while proc.poll() is None:
                    if stop is not None and stop.is_set():
                        proc.terminate()
                        try:
                            proc.wait(timeout=1)
                        except subprocess.TimeoutExpired:
                            proc.kill()
                        return
                    time.sleep(0.03)
                if proc.returncode == 0:
                    return
                log.warning("`say` failed on %r (exit %s)", dev, proc.returncode)


class HubSpeaker:
    """`audio.Speaker`'s interface (speak / is_speaking / wait / stop) on top of the hub."""

    def __init__(self, hub: AudioHub, voice: str | None = None, rate: int = audio.SAY_RATE):
        self.hub = hub
        self.voice = voice
        self.rate = rate
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def speak(self, text: str, block: bool = False) -> None:
        self.wait()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, args=(text,), name="hub-say", daemon=True)
        self._thread.start()
        if block:
            self.wait()

    def _run(self, text: str) -> None:
        try:
            self.hub.say(text, voice=self.voice, rate=self.rate, stop=self._stop)
        except Exception:
            log.exception("say failed")

    def is_speaking(self) -> bool:
        t = self._thread
        return t is not None and t.is_alive()

    def wait(self, poll: float = 0.05) -> None:
        t = self._thread
        if t is not None:
            t.join()

    def stop(self) -> None:
        self._stop.set()
        self.wait()


_default: AudioHub | None = None
_default_lock = threading.Lock()


def default_hub() -> AudioHub:
    """This process's hub (created on first use)."""
    global _default
    with _default_lock:
        if _default is None:
            _default = AudioHub()
        return _default


__all__ = ["AudioHub", "Downsampler", "HubSpeaker", "MicStream", "MicUnavailable", "SpeakerBusy",
           "Subscription", "default_hub"]
