"""The robot's own camera, face detection, and a look-at controller (`reachy track`).

    from reachy import ReachyMini
    from reachy.vision import Camera, make_detector, track

    with ReachyMini(sim=True) as mini, Camera() as cam:
        track(mini, cam, make_detector(), show=True)

The camera is a USB "AK-Camera" mounted a quarter turn off: its image is rotated 90 deg
clockwise (world-up at image-right, world-left at image-top), not mirrored. `Camera.read()`
turns it back upright: portrait, 1080 wide x 1920 tall. It sits in the robot's RIGHT eye, not
on the face's centre line, so look-at angles are corrected for that offset (CAMERA_LENS_MM).

The controller follows the safety rules of behaviors.py: the BODY does the turning and the head
follows it with at most a few degrees extra, every pose is relative to the AWAKE height (`P()`),
and the robot itself still checks each pose against the shells (collision.py).

Needs the `vision` extra (OpenCV). The maths here (rotation, pixel -> angle, the controller)
uses numpy only, so it is testable without OpenCV or a camera.
"""

from __future__ import annotations

import hashlib
import logging
import math
import os
import re
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from .behaviors import P

log = logging.getLogger("reachy.vision")

CAMERA_NAME = "AK-Camera"
MOUNT_ROTATION_CW = 90  # how far the raw image is rotated clockwise from upright
# The sensor's image is also MIRRORED left-right. Found live: with the face at
# the image's left edge the robot turned left and the face stayed at the edge (it ran away).
# After the rotation, flip horizontally so image-left = the robot's left.
MOUNT_MIRROR = True

YUNET_URL = ("https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/"
             "face_detection_yunet_2023mar.onnx")
YUNET_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"


class CameraError(RuntimeError):
    pass


def _cv2():
    try:
        import cv2
    except ImportError as e:  # pragma: no cover - depends on the environment
        raise ImportError("the camera needs OpenCV: install the `vision` extra "
                          "(uv run --extra vision reachy ...)") from e
    return cv2


# --- orientation ----------------------------------------------------------------------------
def upright(frame: np.ndarray, rotation_cw: int = MOUNT_ROTATION_CW, mirror: bool = MOUNT_MIRROR) -> np.ndarray:
    """Undo the mount: rotate back CCW by `rotation_cw`, then undo the sensor's left-right mirror."""
    k = (rotation_cw // 90) % 4
    out = np.rot90(frame, k) if k else frame  # np.rot90 turns CCW
    if mirror:
        out = out[:, ::-1]
    return np.ascontiguousarray(out)


# --- finding the camera ---------------------------------------------------------------------
def _macos_cameras() -> list[tuple[str, str]]:
    """(name, unique id) of each camera, from system_profiler."""
    try:
        out = subprocess.run(["system_profiler", "SPCameraDataType"], capture_output=True, text=True,
                             timeout=10).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    cams, name = [], None
    for line in out.splitlines():
        m = re.match(r"^ {4}(\S.*):\s*$", line)
        if m:
            name = m.group(1)
            continue
        m = re.match(r"^\s+Unique ID:\s*(\S+)", line)
        if m and name:
            cams.append((name, m.group(1)))
            name = None
    return cams


def opencv_index_for(name: str, cameras: list[tuple[str, str]]) -> int | None:
    """OpenCV's AVFoundation backend numbers cameras in order of their unique ID (checked on
    this Mac: the AK-Camera, id 0x111..., is index 0, before the MacBook and iPhone cameras)."""
    ordered = sorted(cameras, key=lambda c: c[1])
    for i, (n, _) in enumerate(ordered):
        if n == name:
            return i
    return None


def find_camera_index(name: str = CAMERA_NAME) -> int | None:
    """$REACHY_CAMERA if set, else the camera called `name` (macOS), else None."""
    env = os.environ.get("REACHY_CAMERA")
    if env not in (None, ""):
        return int(env)
    if sys.platform == "darwin":
        return opencv_index_for(name, _macos_cameras())
    return None


def _backend(cv2) -> int:
    """OpenCV capture backend: DirectShow on Windows (Media Foundation, the default there, is slow
    to open USB cameras and often refuses resolution changes), else the platform default."""
    return cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY


class Camera:
    """The robot camera, read upright.

    index: OpenCV index; None finds the camera by `name` (or $REACHY_CAMERA), else uses 0.
    """

    def __init__(self, index: int | None = None, name: str = CAMERA_NAME,
                 rotation_cw: int = MOUNT_ROTATION_CW, size: tuple[int, int] = (1920, 1080)):
        self.name = name
        self.rotation_cw = rotation_cw
        self.size = size
        self.index = index
        self._cap = None

    def open(self) -> "Camera":
        cv2 = _cv2()
        if self.index is None:
            self.index = find_camera_index(self.name)
            if self.index is None:
                log.warning("no camera named %r found; trying index 0", self.name)
                self.index = 0
        cap = cv2.VideoCapture(self.index, _backend(cv2))
        if not cap.isOpened():
            raise CameraError(f"camera {self.index} ({self.name}) did not open: is it plugged in, "
                              "and does this terminal have camera permission?")
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.size[0])
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.size[1])
        ok, _ = cap.read()
        if not ok:
            cap.release()
            raise CameraError(f"camera {self.index} opened but gave no frame")
        self._cap = cap
        return self

    def read(self) -> np.ndarray | None:
        """One upright BGR frame, or None if the camera gave none."""
        if self._cap is None:
            self.open()
        ok, frame = self._cap.read()
        return upright(frame, self.rotation_cw) if ok and frame is not None else None

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def __enter__(self) -> "Camera":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()


def snapshot(path: str | Path, index: int | None = None, warmup: int = 10) -> np.ndarray:
    """Save one upright frame (after a few frames for auto-exposure to settle)."""
    cv2 = _cv2()
    with Camera(index) as cam:
        frame = None
        for _ in range(max(1, warmup)):
            got = cam.read()
            frame = got if got is not None else frame
        if frame is None:
            raise CameraError("the camera gave no frame")
    if not cv2.imwrite(str(path), frame):
        raise CameraError(f"could not write {path}")
    return frame


# --- faces ----------------------------------------------------------------------------------
@dataclass
class Face:
    x: float
    y: float
    w: float
    h: float
    score: float = 1.0
    # YuNet's five landmarks, pixels: right eye, left eye, nose tip, right and left mouth
    # corners (the person's right/left). None from detectors without them (Haar).
    landmarks: tuple[tuple[float, float], ...] | None = None

    @property
    def center(self) -> tuple[float, float]:
        return self.x + self.w / 2, self.y + self.h / 2

    @property
    def area(self) -> float:
        return self.w * self.h


def _cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(base) / "reachy"


def yunet_model(download: bool = True) -> Path | None:
    """The YuNet ONNX model (230 kB), downloaded once into ~/.cache/reachy and checked."""
    p = _cache_dir() / "face_detection_yunet_2023mar.onnx"

    def ok(f: Path) -> bool:
        return f.exists() and hashlib.sha256(f.read_bytes()).hexdigest() == YUNET_SHA256

    if ok(p):
        return p
    if not download:
        return None
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".part")
        with urllib.request.urlopen(YUNET_URL, timeout=20) as r:
            tmp.write_bytes(r.read())
        if not ok(tmp):
            tmp.unlink(missing_ok=True)
            log.warning("YuNet download did not match its checksum")
            return None
        tmp.replace(p)
        return p
    except OSError as e:
        log.warning("could not download YuNet (%s)", e)
        return None


class _Scaled:
    """Detect on a copy scaled to `width` px wide (fast on 1080x1920 frames), boxes in full size."""

    width = 320

    def detect(self, frame: np.ndarray) -> list[Face]:
        cv2 = _cv2()
        s = min(1.0, self.width / frame.shape[1])
        small = cv2.resize(frame, None, fx=s, fy=s, interpolation=cv2.INTER_AREA) if s < 1 else frame
        return [Face(f.x / s, f.y / s, f.w / s, f.h / s, f.score,
                     None if f.landmarks is None else tuple((x / s, y / s) for x, y in f.landmarks))
                for f in self._detect(small)]

    def _detect(self, frame: np.ndarray) -> list[Face]:
        raise NotImplementedError


class YuNetDetector(_Scaled):
    name = "yunet"

    def __init__(self, model: Path, score: float = 0.7):
        cv2 = _cv2()
        self._net = cv2.FaceDetectorYN.create(str(model), "", (320, 320), score)

    def _detect(self, frame):
        h, w = frame.shape[:2]
        self._net.setInputSize((w, h))
        _, rows = self._net.detect(frame)
        return [] if rows is None else [
            Face(*map(float, r[:4]), float(r[-1]),
                 tuple((float(r[i]), float(r[i + 1])) for i in range(4, 14, 2)) if len(r) >= 15 else None)
            for r in rows]


class HaarDetector(_Scaled):
    name = "haar"

    def __init__(self):
        cv2 = _cv2()
        self._c = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))

    def _detect(self, frame):
        cv2 = _cv2()
        gray = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        return [Face(*map(float, b)) for b in self._c.detectMultiScale(gray, 1.1, 5, minSize=(24, 24))]


def make_detector(kind: str = "auto"):
    """'yunet' (better; downloads its small model once), 'haar' (built into OpenCV), or 'auto'."""
    if kind in ("auto", "yunet"):
        m = yunet_model()
        if m is not None:
            try:
                return YuNetDetector(m)
            except Exception as e:  # an OpenCV without FaceDetectorYN
                log.warning("YuNet unavailable (%s)", e)
        if kind == "yunet":
            raise RuntimeError("YuNet model unavailable")
        log.warning("using the Haar cascade instead of YuNet")
    return HaarDetector()


# --- look-at control ------------------------------------------------------------------------
# The camera, from the CAD (text-to-cad models/reachy_mini_hobby/src/camera.py):
# an OV4689 sensor (16:9, 1920x1080) behind an M12 lens with a 92 deg DIAGONAL field of view,
# mounted a quarter turn off, so the upright frame is portrait (1080 wide x 1920 tall):
# horizontal FOV 2*atan(tan 46 * 9/sqrt(337)) = 53.8 deg, vertical 2*atan(tan 46 * 16/sqrt(337)) = 84.1 deg.
CAMERA_DIAG_FOV_DEG = 92.0
# It is NOT on the face's centre line (Pollen's is, at (39.5, 0, 52.5)): it sits in the robot's
# big RIGHT eye. Lens position in the head frame, mm: +X forward, +Y the robot's left, +Z up,
# origin at the head origin (Pollen's "head" site). At 0.8 m the 32.5 mm sideways offset is 2.3 deg.
CAMERA_LENS_MM = (35.0, -32.5, 52.5)
# What the robot aims at a face: the point between its eyes, on the centre line at the lens height.
AIM_POINT_MM = (35.0, 0.0, 52.5)
FACE_WIDTH_MM = 150.0  # a typical adult face box, to guess distance from its size in pixels
DEFAULT_DISTANCE_MM = 800.0  # when the face size is unknown
DISTANCE_RANGE_MM = (250.0, 4000.0)


def focal_px(width: int, height: int, diag_fov_deg: float = CAMERA_DIAG_FOV_DEG) -> float:
    """Pinhole focal length in pixels (square pixels) from the diagonal FOV."""
    return (math.hypot(width, height) / 2) / math.tan(math.radians(diag_fov_deg) / 2)


def fov_deg(width: int, height: int, diag_fov_deg: float = CAMERA_DIAG_FOV_DEG) -> tuple[float, float]:
    """(horizontal, vertical) FOV of a width x height frame, from its diagonal FOV."""
    f = focal_px(width, height, diag_fov_deg)
    return 2 * math.degrees(math.atan(width / 2 / f)), 2 * math.degrees(math.atan(height / 2 / f))


def pixel_to_angles(u: float, v: float, width: int, height: int,
                    diag_fov_deg: float = CAMERA_DIAG_FOV_DEG) -> tuple[float, float]:
    """(yaw, pitch) in degrees of the CAMERA ray through pixel (u, v) of an UPRIGHT frame.

    Robot convention: yaw + = turn LEFT (so a face on the image's right gives a negative yaw),
    pitch + = nose DOWN (a face low in the image gives a positive pitch). Pinhole model.
    """
    f = focal_px(width, height, diag_fov_deg)
    yaw = -math.degrees(math.atan((u - width / 2) / f))
    pitch = math.degrees(math.atan((v - height / 2) / f))
    return yaw, pitch


def face_distance_mm(face_width_px: float | None, width: int, height: int,
                     diag_fov_deg: float = CAMERA_DIAG_FOV_DEG) -> float:
    """Distance to a face from its box width (FACE_WIDTH_MM), or DEFAULT_DISTANCE_MM if unknown."""
    if not face_width_px or face_width_px <= 0:
        return DEFAULT_DISTANCE_MM
    d = focal_px(width, height, diag_fov_deg) * FACE_WIDTH_MM / face_width_px
    return float(np.clip(d, *DISTANCE_RANGE_MM))


def look_angles(u: float, v: float, width: int, height: int, distance_mm: float = DEFAULT_DISTANCE_MM,
                diag_fov_deg: float = CAMERA_DIAG_FOV_DEG, camera_mm=CAMERA_LENS_MM,
                aim_mm=AIM_POINT_MM) -> tuple[float, float]:
    """(yaw, pitch) error, degrees, that points the robot's face (AIM_POINT_MM) at the face seen at
    pixel (u, v), `distance_mm` from the lens: the camera ray, corrected for the lens sitting off
    the centre line (parallax). Angles are taken at the aim point; the head really turns about
    its origin a few cm behind, a small second-order error the closed loop absorbs.
    """
    cy, cp = (math.radians(a) for a in pixel_to_angles(u, v, width, height, diag_fov_deg))
    ray = np.array([math.cos(cp) * math.cos(cy), math.cos(cp) * math.sin(cy), -math.sin(cp)])
    p = np.asarray(camera_mm, float) + distance_mm * ray - np.asarray(aim_mm, float)
    yaw = math.degrees(math.atan2(p[1], p[0]))
    pitch = -math.degrees(math.atan2(p[2], math.hypot(p[0], p[1])))
    return yaw, pitch


@dataclass
class TrackConfig:
    diag_fov_deg: float = CAMERA_DIAG_FOV_DEG  # from the lens spec; not measured on the robot
    camera_mm: tuple[float, float, float] = CAMERA_LENS_MM  # the lens, in the head frame (parallax)
    deadband_deg: float = 3.0  # ignore errors smaller than this
    smoothing_s: float = 0.4  # low-pass time constant on the target
    max_rate_deg_s: float = 30.0  # how fast the gaze may move
    # A frame shows the head where it was ~latency_s ago (camera + servo lag). Its error is
    # added to the gaze commanded THEN, not now: without this the loop winds up and swings
    # (with a still face it wandered "randomly").
    latency_s: float = 0.35
    error_gain: float = 0.7  # take this fraction of the seen error per update
    return_rate_deg_s: float = 30.0  # gliding home when the face is lost
    lost_after_s: float = 2.0
    body_yaw_deg: tuple[float, float] = (-45.0, 45.0)
    pitch_deg: tuple[float, float] = (-15.0, 10.0)  # - = up, + = down
    head_extra_gain: float = 0.15  # the head leads the body by this fraction of the turn...
    head_extra_max_deg: float = 6.0  # ...but never more than this
    # Looking down, the head also rises a little (mm above AWAKE per degree of down pitch):
    # at pitch +10 with the head 6 deg past the body the gap is only 2.5 mm at AWAKE height,
    # 4.4 mm with this 4 mm lift (collision.real_gap).
    lift_mm_per_down_deg: float = 0.4


@dataclass
class Command:
    body_yaw: float  # deg, + = left
    head_extra: float  # deg, head yaw beyond the body
    pitch: float  # deg, + = down
    z: float = 0.0  # mm above AWAKE

    @property
    def gaze_yaw(self) -> float:
        return self.body_yaw + self.head_extra


class LookController:
    """Turns face detections into a smooth, rate-limited, clamped gaze.

    Call `update(face_center, (h, w), now, face_width)` every frame (face_center None when no
    face). The camera rides on the head, so a face's direction = current gaze + its error.
    """

    def __init__(self, cfg: TrackConfig | None = None):
        self.cfg = cfg or TrackConfig()
        self.yaw = 0.0  # gaze actually commanded (deg)
        self.pitch = 0.0
        self.target_yaw = 0.0  # low-passed target
        self.target_pitch = 0.0
        self.last_seen: float | None = None
        self.last_t: float | None = None
        self.lost = True
        self.history: list[tuple[float, float, float]] = []  # (t, yaw, pitch) commanded

    def _gaze_at(self, t: float) -> tuple[float, float]:
        """The gaze commanded at time t (what a camera frame taken then shows)."""
        for ht, hy, hp in reversed(self.history):
            if ht <= t:
                return hy, hp
        return (self.history[0][1], self.history[0][2]) if self.history else (self.yaw, self.pitch)

    def _clamp(self, yaw: float, pitch: float) -> tuple[float, float]:
        c = self.cfg
        y = float(np.clip(yaw, c.body_yaw_deg[0] - c.head_extra_max_deg, c.body_yaw_deg[1] + c.head_extra_max_deg))
        return y, float(np.clip(pitch, *c.pitch_deg))

    def split(self, gaze_yaw: float) -> tuple[float, float]:
        """Gaze -> (body yaw, head extra): the body does the turning."""
        c = self.cfg
        extra = float(np.clip(gaze_yaw * c.head_extra_gain, -c.head_extra_max_deg, c.head_extra_max_deg))
        body = float(np.clip(gaze_yaw - extra, *c.body_yaw_deg))
        extra = float(np.clip(gaze_yaw - body, -c.head_extra_max_deg, c.head_extra_max_deg))
        return body, extra

    def update(self, face_center: tuple[float, float] | None, frame_hw: tuple[int, int], now: float,
               face_width: float | None = None) -> Command:
        c = self.cfg
        dt = 0.0 if self.last_t is None else min(max(now - self.last_t, 0.0), 0.2)
        self.last_t = now
        rate = c.max_rate_deg_s
        if face_center is not None:
            self.last_seen, self.lost = now, False
            h, w = frame_hw[:2]
            dist = face_distance_mm(face_width, w, h, c.diag_fov_deg)
            ey, ep = look_angles(face_center[0], face_center[1], w, h, dist, c.diag_fov_deg, c.camera_mm)
            seen_y, seen_p = self._gaze_at(now - c.latency_s)
            want_y = seen_y + c.error_gain * ey if abs(ey) > c.deadband_deg else self.target_yaw
            want_p = seen_p + c.error_gain * ep if abs(ep) > c.deadband_deg else self.target_pitch
            want_y, want_p = self._clamp(want_y, want_p)
            a = 1.0 - math.exp(-dt / c.smoothing_s) if c.smoothing_s > 0 else 1.0
            self.target_yaw += (want_y - self.target_yaw) * a
            self.target_pitch += (want_p - self.target_pitch) * a
        elif self.last_seen is None or now - self.last_seen >= c.lost_after_s:
            self.lost = True
            self.target_yaw, self.target_pitch = 0.0, 0.0
            rate = c.return_rate_deg_s
        step = rate * dt
        self.yaw += float(np.clip(self.target_yaw - self.yaw, -step, step))
        self.pitch += float(np.clip(self.target_pitch - self.pitch, -step, step))
        self.yaw, self.pitch = self._clamp(self.yaw, self.pitch)
        self.history.append((now, self.yaw, self.pitch))
        self.history = [h for h in self.history if h[0] >= now - 2.0]
        body, extra = self.split(self.yaw)
        return Command(body, extra, self.pitch, c.lift_mm_per_down_deg * max(self.pitch, 0.0))


def head_pose(cmd: Command) -> np.ndarray:
    """The head pose for a command: what behaviors.turn() sends (P(yaw=body+extra, pitch=..., z=...))."""
    return P(z=cmd.z, yaw=cmd.body_yaw + cmd.head_extra, pitch=cmd.pitch)


def send(mini, cmd: Command) -> None:
    """Stream a command: the pose `behaviors.turn(mini, body, extra, pitch=..., z=...)` would
    go to, sent with set_target every frame instead of a blocking goto_target."""
    mini.set_target(head=head_pose(cmd), body_yaw=math.radians(cmd.body_yaw))


# --- the loop -------------------------------------------------------------------------------
@dataclass
class TrackStats:
    frames: int = 0
    with_face: int = 0
    commands: list = field(default_factory=list)


def _draw(frame, face: Face | None, cmd: Command, lost: bool):
    cv2 = _cv2()
    img = frame.copy()
    if face is not None:
        x, y, w, h = (int(round(v)) for v in (face.x, face.y, face.w, face.h))
        cv2.rectangle(img, (x, y), (x + w, y + h), (0, 255, 0), 4)
        cv2.circle(img, (int(face.center[0]), int(face.center[1])), 8, (0, 255, 0), -1)
    H, W = img.shape[:2]
    cv2.drawMarker(img, (W // 2, H // 2), (255, 255, 255), cv2.MARKER_CROSS, 40, 2)
    txt = f"body {cmd.body_yaw:+.1f}  head {cmd.head_extra:+.1f}  pitch {cmd.pitch:+.1f}" + ("  (no face)" if lost else "")
    cv2.putText(img, txt, (20, 50), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 3)
    s = min(1.0, 720 / H)
    return cv2.resize(img, None, fx=s, fy=s) if s < 1 else img


def track(mini, camera, detector, controller: LookController | None = None, show: bool = False,
          duration: float | None = None, clock=time.monotonic, max_frames: int | None = None,
          keep_commands: bool = False) -> TrackStats:
    """Follow the biggest face until Ctrl-C, q/Esc in the preview, or `duration` seconds."""
    ctl = controller or LookController()
    stats = TrackStats()
    mini.goto_target(head=P(), body_yaw=0.0, duration=1.0)
    t0 = clock()
    no_frame_since = None
    try:
        while (duration is None or clock() - t0 < duration) and (max_frames is None or stats.frames < max_frames):
            frame = camera.read()
            now = clock()
            if frame is None:
                no_frame_since = no_frame_since or now
                if now - no_frame_since > 2.0:
                    raise CameraError("the camera stopped giving frames")
                cmd = ctl.update(None, (1, 1), now)
                send(mini, cmd)
                time.sleep(0.02)
                continue
            no_frame_since = None
            stats.frames += 1
            faces = detector.detect(frame)
            face = max(faces, key=lambda f: f.area) if faces else None
            stats.with_face += face is not None
            cmd = ctl.update(face.center if face else None, frame.shape[:2], now, face.w if face else None)
            send(mini, cmd)
            if keep_commands:
                stats.commands.append(cmd)
            if show:
                cv2 = _cv2()
                cv2.imshow("reachy track", _draw(frame, face, cmd, ctl.lost))
                if cv2.waitKey(1) & 0xFF in (ord("q"), 27):
                    break
    except KeyboardInterrupt:
        pass
    finally:
        mini.goto_target(head=P(), body_yaw=0.0, duration=1.0)  # glide home
        if show:
            _cv2().destroyAllWindows()
    return stats
