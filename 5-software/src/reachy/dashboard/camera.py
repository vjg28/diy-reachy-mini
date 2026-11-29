"""One shared reader for the robot's camera, for every browser and the talk's snapshot tool.

The reader thread opens the camera on first demand, keeps reading (so frames never go stale in
the driver's buffer), and every 1/fps encodes the newest upright frame, scaled to `width`
pixels wide, as JPEG. Clients wait for the next JPEG by sequence number. With nobody asking
for `idle_close_s`, the camera is released.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from collections.abc import Callable

import numpy as np

log = logging.getLogger("reachy.dashboard.camera")


class CameraUnavailable(RuntimeError):
    pass


def _default_open():
    from .. import vision as V

    env = os.environ.get("REACHY_CAMERA")
    return V.Camera(index=int(env) if env not in (None, "") else 0).open()  # the robot's eye: index 0


def _default_encode(frame: np.ndarray, width: int) -> bytes:
    from ..vision import _cv2

    cv2 = _cv2()
    h, w = frame.shape[:2]
    if w != width:
        frame = cv2.resize(frame, (width, max(1, int(round(h * width / w)))), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
    if not ok:
        raise RuntimeError("could not encode the frame as JPEG")
    return buf.tobytes()


class CameraHub:
    def __init__(self, open_camera: Callable[[], object] | None = None,
                 encode: Callable[[np.ndarray, int], bytes] | None = None,
                 fps: float = 10.0, width: int = 640, idle_close_s: float = 10.0):
        self._open = open_camera or _default_open
        self._encode = encode or _default_encode
        self.period = 1.0 / fps
        self.width = width
        self.idle_close_s = idle_close_s
        self._cond = threading.Condition()
        self._jpeg: bytes | None = None
        self._frame: np.ndarray | None = None
        self._seq = 0
        self._error: str | None = None
        self._wanted = 0.0  # monotonic time of the last request
        self.index: int | None = None  # the OpenCV index of the open camera
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def streaming(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    @property
    def ok(self) -> bool | None:
        """True while frames come, False after the camera failed, None if never tried."""
        if self.streaming and self._jpeg is not None:
            return True
        return False if self._error else None

    def _ensure(self) -> None:
        self._wanted = time.monotonic()
        with self._cond:
            if not self.streaming:
                self._error = None
                self._jpeg, self._frame = None, None
                self._stop.clear()
                self._thread = threading.Thread(target=self._run, name="camera", daemon=True)
                self._thread.start()

    def _run(self) -> None:
        try:
            cam = self._open()
        except Exception as e:
            log.warning("camera did not open: %s", e)
            with self._cond:
                self._error = str(e) or type(e).__name__
                self._cond.notify_all()
            return
        self.index = getattr(cam, "index", None)
        log.info("camera open (index %s)", self.index)
        next_t = 0.0
        try:
            while not self._stop.is_set():
                if time.monotonic() - self._wanted > self.idle_close_s:
                    break
                frame = cam.read()
                if frame is None:
                    with self._cond:
                        self._error = "the camera gave no frame"
                        self._cond.notify_all()
                    time.sleep(0.2)
                    continue
                now = time.monotonic()
                if now < next_t:
                    time.sleep(0.002)
                    continue
                next_t = now + self.period
                jpg = self._encode(frame, self.width)
                with self._cond:
                    self._frame, self._jpeg, self._error = frame, jpg, None
                    self._seq += 1
                    self._cond.notify_all()
                time.sleep(0.001)
        except Exception as e:
            log.exception("camera reader stopped")
            with self._cond:
                self._error = str(e) or type(e).__name__
                self._cond.notify_all()
        finally:
            try:
                cam.close()
            except Exception:
                pass
            with self._cond:
                self._jpeg = None
                self._cond.notify_all()
            log.info("camera closed")

    def next_jpeg(self, after: int = 0, timeout: float = 5.0) -> tuple[int, bytes]:
        """The first JPEG with sequence number > `after`. Raises CameraUnavailable."""
        self._ensure()
        end = time.monotonic() + timeout
        with self._cond:
            while True:
                if self._jpeg is not None and self._seq > after:
                    return self._seq, self._jpeg
                if self._error and not self.streaming:
                    raise CameraUnavailable(self._error)
                left = end - time.monotonic()
                if left <= 0:
                    raise CameraUnavailable(self._error or "no frame from the camera")
                self._cond.wait(min(left, 0.5))
                self._wanted = time.monotonic()

    def jpeg(self, timeout: float = 5.0) -> bytes:
        return self.next_jpeg(0, timeout)[1]

    def frame(self, timeout: float = 5.0) -> np.ndarray:
        """The newest upright frame at full size (for the talk's camera tool)."""
        self.next_jpeg(0, timeout)
        with self._cond:
            if self._frame is None:
                raise CameraUnavailable("no frame from the camera")
            return self._frame

    def close(self) -> None:
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout=2)


__all__ = ["CameraHub", "CameraUnavailable"]
