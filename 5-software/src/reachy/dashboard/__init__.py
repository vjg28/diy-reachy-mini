"""Web dashboard for the robot: `reachy dashboard` (needs `pip install 'reachy-mini-software[dashboard]'`).

FastAPI and uvicorn are imported only when the dashboard is built or served, so `import reachy`
works without the extra.
"""

from __future__ import annotations


def create_app(mini, **kw):
    """FastAPI app driving `mini` (see `reachy.dashboard.app`; `kw` injects fakes for tests)."""
    from .app import create_app as _create

    return _create(mini, **kw)


def serve(host: str = "0.0.0.0", port: int = 8000, sim: bool = False, robot_port: str | None = None,
          open_browser: bool = False, exit_with_stdin: bool = False) -> None:
    """Open the robot, serve the dashboard until Ctrl-C, then close the robot.

    open_browser: open the page in the default browser once the server answers.
    exit_with_stdin: stop (cleanly, robot asleep) when stdin reaches end of file. The desktop
    launchers (`packaging/`) hold a pipe to it, so quitting the app, or the app dying, ends the
    server on every platform without signals (Windows has no SIGINT for a windowless child).
    """
    try:
        import uvicorn
    except ImportError:
        raise SystemExit("the dashboard needs its extra: uv sync --extra dashboard "
                         "(or pip install 'reachy-mini-software[dashboard]')") from None
    from .. import ReachyMini

    import os
    import subprocess
    import sys

    # plan every move in a separate low-priority process, so each starts at once later
    # (preexec_fn does not exist on Windows: there the process gets a lower priority class instead)
    low = ({"preexec_fn": lambda: os.nice(10)} if hasattr(os, "nice")
           else {"creationflags": getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)})
    warm = subprocess.Popen([sys.executable, "-m", "reachy.moves"], stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **low)
    from ..behaviors import goto_sleep

    import logging

    if logging.getLogger("reachy").level == logging.NOTSET:  # INFO lines for Dev mode's log view
        logging.getLogger("reachy").setLevel(logging.INFO)  # (the console still shows WARNING+)
    logging.getLogger("reachy.ai").setLevel(logging.INFO)  # AI mode's diagnostics ("heard ... -> name score")

    with ReachyMini(port=robot_port, sim=sim) as mini:
        goto_sleep(mini)  # the app starts and ends with the robot resting (quiet, less hiss)
        app = create_app(mini)
        where = "simulated" if mini.board.simulated else mini.board.port
        print(f"Reachy dashboard ({where}): http://localhost:{port}")
        if host in ("0.0.0.0", "::"):
            print(f"  from a phone on the same Wi-Fi: http://{_lan_ip()}:{port}")
        print("  Ctrl-C to stop", flush=True)
        # open camera streams and sockets get 3 s to finish, so quitting never hangs on a browser tab
        server = uvicorn.Server(uvicorn.Config(app, host=host, port=port, log_level="warning",
                                               timeout_graceful_shutdown=3))
        if exit_with_stdin:
            _stop_on_stdin_eof(server)
        if open_browser:
            _open_when_up(server, f"http://{'127.0.0.1' if host in ('0.0.0.0', '::') else host}:{port}/")
        try:
            server.run()
        finally:
            warm.terminate()
            try:
                goto_sleep(mini)
            except Exception:
                pass


def _stop_on_stdin_eof(server) -> None:
    """Ask uvicorn to shut down once stdin is closed (the launcher quit or died)."""
    import sys
    import threading

    def watch():
        try:
            while sys.stdin.buffer.read(1024):
                pass
        except (OSError, ValueError, AttributeError):
            return  # no usable stdin: never stop because of it
        print("stdin closed: stopping", flush=True)
        server.should_exit = True

    threading.Thread(target=watch, name="stdin-eof", daemon=True).start()


def _open_when_up(server, url: str) -> None:
    import threading
    import time
    import webbrowser

    def wait_then_open():
        end = time.monotonic() + 60
        while not server.started and time.monotonic() < end and not server.should_exit:
            time.sleep(0.1)
        if server.started:
            webbrowser.open(url)

    threading.Thread(target=wait_then_open, name="open-browser", daemon=True).start()


def _lan_ip() -> str:
    import socket

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no packet is sent; this just picks the route
            return s.getsockname()[0]
    except OSError:
        return "<this-computer's-ip>"


__all__ = ["create_app", "serve"]
