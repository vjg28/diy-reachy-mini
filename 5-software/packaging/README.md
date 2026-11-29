# Desktop apps: Reachy for macOS and Windows

"Install an app, plug in the robot, it works." Both apps are small launchers, not frozen Python: they carry the `reachy` wheel, pinned requirements and a pinned [uv](https://docs.astral.sh/uv/), and on first launch install Python and the dependencies into the user's own folders (internet needed once, a few minutes). Then they run `reachy dashboard --host 127.0.0.1 --port <free port> --exit-with-stdin` and open the browser.

| Path | What it is |
| --- | --- |
| `common/stage.py` | the payload both apps carry: the wheel (from this working tree), `requirements.txt` exported from `uv.lock` with hashes (extras `dashboard moves vision voice`), `calibration.default.json` (this repo's `calibration.json`), `firmware/`, a build id |
| `common/fetch_uv.py` | downloads the pinned uv (0.13.9) and checks its SHA-256 into `packaging/.cache/` |
| `common/make_icon.py` | draws the icon (Pillow) into `.iconset`, `.icns` and `.ico` |
| `macos/build.sh` | builds `dist/Reachy.app` and `dist/Reachy-<version>.dmg` |
| `macos/Reachy.swift` | the app itself: progress window, server, single instance, Quit |
| `macos/bootstrap.sh` | install / update steps the app runs on each launch (fast when nothing changed) |
| `macos/sign_and_notarize.sh` | stub for signing with a Developer ID later |
| `windows/build.ps1` | builds `dist\Reachy-Setup-<version>.exe` on a Windows machine (Inno Setup 6) |
| `windows/reachy.iss` | the installer: `%LOCALAPPDATA%\Reachy`, Start-menu and desktop shortcuts, icon |
| `windows/Reachy.ps1`, `Reachy.vbs` | the launcher (same steps as macOS) with a notification-area icon; the `.vbs` starts it with no console window |
| `github/build-apps.yml` | CI for both; copy to `.github/workflows/` once the repo has a remote |

Outputs (`packaging/build/`, `packaging/dist/`, `packaging/.cache/`, `*.dmg`) are gitignored. The wheel is built from the working tree, uncommitted changes included: build from a clean checkout for a release.

## Build

macOS (Xcode command line tools and uv):

```bash
packaging/macos/build.sh                     # asks whether to seed ~/.reachy/calibration.json
packaging/macos/build.sh --seed-calibration  # seeds it (only if missing) without asking
packaging/macos/build.sh --no-seed           # CI
```

Windows (uv and Inno Setup 6):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
```

## Where things live

| | macOS | Windows |
| --- | --- | --- |
| app | `/Applications/Reachy.app` | `%LOCALAPPDATA%\Reachy\app\` |
| Python, venv, uv cache, moves (`REACHY_DATA`) | `~/Library/Application Support/Reachy/` | `%LOCALAPPDATA%\Reachy\runtime\` |
| logs (`launcher.log`, `server.log`) | `~/Library/Logs/Reachy/` | `%LOCALAPPDATA%\Reachy\logs\` |
| settings, `calibration.json`, `app.env` | `~/.reachy/` | `%USERPROFILE%\.reachy\` |

**Calibration:** the app uses `~/.reachy/calibration.json` (`REACHY_CALIBRATION` points there). Only if it is missing does it copy the default it carries, which is this repo's `calibration.json` at build time. A checkout's `reachy` commands keep using the repo's file, so after recalibrating from the repo, copy it to `~/.reachy/` too (or run `build.sh --seed-calibration` before the file exists).

**`~/.reachy/app.env`** (optional, `KEY=VALUE` lines) is passed to the server; the real environment wins over it. Useful keys: `REACHY_SIM=1` (no hardware: the app never opens the serial port), `REACHY_PORT=8780` (first port tried; the next free one is used if busy), `REACHY_CAMERA=1` (OpenCV index), `REACHY_DATA`, `REACHY_CALIBRATION`. For tests, the macOS app also honours `HOME`, `REACHY_HOME`, `REACHY_APP_SUPPORT` and `REACHY_LOG_DIR`.

**Updates:** install the newer app over the old one (drag it to Applications again; run the new setup on Windows). Each build has an id; when it differs from the installed one, the next launch re-syncs the dependencies and reinstalls the wheel. Python and the cache stay.

**Stopping:** the app holds a pipe to the server's stdin (`--exit-with-stdin`). Quitting closes it: uvicorn stops (3 s for open browser streams), `serve` puts the robot to sleep and the serial port is closed. If that takes over 15 s the launcher sends SIGTERM, then kills. If the launcher itself crashes the pipe closes as well, so the server never outlives it.

## macOS notes

- Unsigned (ad-hoc signature only). First open: right-click Reachy > Open > Open. On macOS 15+ if there is no Open button: System Settings > Privacy & Security > Open Anyway. `macos/sign_and_notarize.sh` is the place for a Developer ID later.
- `LSMinimumSystemVersion` is 15.0 because opencv-python 5.1's macOS wheels (arm64 and x86_64) need it. Both architectures are in the app (universal launcher and uv).
- Camera and microphone prompts name Reachy (`NSCameraUsageDescription`, `NSMicrophoneUsageDescription`): the server is the app's child, so macOS asks on its behalf.
- The mic-volume helper (`reachy.audio`) is prebuilt into the app and copied to `~/Library/Caches/reachy/micvol-<tag>`, so a Mac without developer tools is never asked to install them.
- Single instance: an `flock` on `Application Support/Reachy/launcher.lock`; a second launch (e.g. from the dmg while the installed one runs) opens the page and exits. Clicking the Dock icon opens the page again.
- No robot plugged in: "Reachy isn't connected" with Try Again.

Uninstall: drag Reachy.app to the Bin, delete `~/Library/Application Support/Reachy` and `~/Library/Logs/Reachy`. `~/.reachy` holds the settings and calibration.

## Windows notes (written carefully, not yet run on Windows)

- **Servo board:** `hardware.find_port` matches the RP2040's USB vendor id (0x2E8A) through pyserial's `list_ports`, which reports VID/PID on Windows too, so it finds the board's COM port (e.g. `COM5`) with no driver install (Windows 10+ has the USB CDC driver built in). MicroPython's USB serial needs no extra driver.
- **Speech:** there is no `say`. `reachy.audio.say_command` now speaks through SAPI (`System.Speech` in PowerShell) on Windows, behind the same speaker interface (`Speaker`, `AudioHub.say`). It always speaks on the **default output**: make the robot's USB sound card the default playback device (Sound settings). The voice picker in Settings is empty on Windows (it lists macOS voices); speech uses the Windows default voice.
- **Camera:** `vision.Camera` opens cameras with DirectShow (`CAP_DSHOW`) on Windows: Media Foundation, OpenCV's default there, is slow to open USB cameras and often refuses resolution changes. On a laptop with a built-in webcam the robot's camera is usually index 1: put `REACHY_CAMERA=1` in `%USERPROFILE%\.reachy\app.env`. (Finding the camera by name is macOS only.)
- **Mic volume:** the helper that resets the robot card's mic to 100% is macOS only. On Windows set the robot mic's level to 100 once in Sound settings > Recording.
- **Background planning:** `serve` starts the move planner at below-normal priority on Windows (`os.nice` and `preexec_fn` do not exist there).
- Python 3.13 is installed by uv (Settings' `os.fchmod` needs 3.13 on Windows). x64 only: ctranslate2 (speech-to-text) has no Windows-on-Arm wheel.
- Quitting is from the notification-area icon (right-click > Quit Reachy). Logging off also stops the server. The installer asks a running Reachy to quit before updating or uninstalling.
- Uninstalling (Settings > Apps) removes the app, Python and logs, and keeps `%USERPROFILE%\.reachy`.
