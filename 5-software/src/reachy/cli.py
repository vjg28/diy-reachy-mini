"""`reachy` command line.

    reachy status                 board, pulses, calibration
    reachy neutral                head level, arms at their calibrated home
    reachy do nod shake dance     run behaviours in order (see `reachy list`)
    reachy pose --pitch 10 --yaw 20 --z 5
    reachy --sim do dance         no hardware
    reachy dashboard --sim        web page on http://localhost:8000 (needs the `dashboard` extra)
    reachy say "Hello there"      speak, with a little head motion
    reachy talk --sim             talk with Claude (needs the `voice` extra; --keyboard to type)
    reachy moves [emotions|dances]  Pollen's recorded moves, with what each is for
    reachy play cheerful1         play one (--speed 1.5, --no-sound; --random emotions)
    reachy track --sim --show     follow a face with the robot camera (needs the `vision` extra)
    reachy snapshot out.jpg       save one upright frame from the robot camera
    reachy mcp --sim              the robot as an MCP server on stdio, for Claude (needs the `mcp` extra)
    reachy mcp-config             JSON to connect Claude Desktop / Claude Code to `reachy mcp`
"""

from __future__ import annotations

import argparse
import logging
import sys

import numpy as np


def main(argv=None) -> int:
    from . import ReachyMini, create_head_pose
    from .behaviors import BEHAVIORS

    ap = argparse.ArgumentParser(prog="reachy", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port")
    ap.add_argument("--sim", action="store_true", help="no hardware")
    ap.add_argument("-v", "--verbose", action="store_true")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    sub.add_parser("list")
    sub.add_parser("neutral")
    d = sub.add_parser("do"); d.add_argument("names", nargs="+")
    p = sub.add_parser("pose")
    for k in ("x", "y", "z", "roll", "pitch", "yaw", "body_yaw", "ant_r", "ant_l"):
        p.add_argument(f"--{k}", type=float, default=0.0)
    p.add_argument("--duration", type=float, default=1.0)
    w = sub.add_parser("dashboard", help="web page to drive the robot (needs the `dashboard` extra)")
    w.add_argument("--host", default="0.0.0.0", help="0.0.0.0 = reachable from other devices on the network")
    w.add_argument("--port", dest="http_port", type=int, default=8000)
    w.add_argument("--sim", dest="dash_sim", action="store_true", help="no hardware")
    w.add_argument("--open-browser", action="store_true", help="open the page in the browser once it is up")
    w.add_argument("--exit-with-stdin", action="store_true",
                   help="stop cleanly when stdin closes (used by the desktop app launchers)")
    s = sub.add_parser("say", help="speak a sentence with a little head motion")
    s.add_argument("text", nargs="+")
    t = sub.add_parser("talk", help="talk with Claude: listen, answer, move (needs the `voice` extra)")
    t.add_argument("--keyboard", action="store_true", help="type instead of using the microphone")
    t.add_argument("--offline", action="store_true", help="canned/echo replies, no Claude")
    t.add_argument("--model", default=None, help="Claude model id (default: claude-opus-5-5 or $REACHY_MODEL)")
    t.add_argument("--whisper", default="base.en", help="faster-whisper model: tiny.en, base.en, small.en")
    for v in (s, t):
        v.add_argument("--sim", dest="voice_sim", action="store_true", help="no hardware")
    mv = sub.add_parser("moves", help="list Pollen's recorded emotions and dances")
    mv.add_argument("library", nargs="?", choices=("emotions", "dances"))
    pl = sub.add_parser("play", help="play a recorded move (see `reachy moves`)")
    pl.add_argument("name", nargs="?")
    pl.add_argument("--random", choices=("emotions", "dances"), help="a random move from that library")
    pl.add_argument("--speed", type=float, default=1.0)
    pl.add_argument("--no-sound", action="store_true")
    pl.add_argument("--sim", dest="play_sim", action="store_true", help="no hardware")
    tr = sub.add_parser("track", help="follow a face with the robot camera (needs the `vision` extra)")
    tr.add_argument("--show", action="store_true", help="preview window with the face box (q/Esc quits)")
    tr.add_argument("--fov", type=float, default=92.0, help="camera DIAGONAL FOV, deg (lens spec: 92)")
    tr.add_argument("--detector", choices=("auto", "yunet", "haar"), default="auto")
    tr.add_argument("--duration", type=float, default=None, help="stop after this many seconds")
    tr.add_argument("--sim", dest="track_sim", action="store_true", help="no hardware")
    sn = sub.add_parser("snapshot", help="save one upright frame from the robot camera")
    sn.add_argument("out")
    for v in (tr, sn):
        v.add_argument("--camera", type=int, default=None, help="OpenCV index (default: find AK-Camera; $REACHY_CAMERA)")
    mc = sub.add_parser("mcp", help="serve the robot to a Claude client over MCP stdio (needs the `mcp` extra)")
    mc.add_argument("--sim", dest="mcp_sim", action="store_true", help="no hardware")
    cf = sub.add_parser("mcp-config", help="print the MCP config JSON for Claude Desktop / Claude Code")
    cf.add_argument("--sim", dest="mcp_sim", action="store_true", help="configure the server with --sim")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO if a.verbose else logging.WARNING, format="%(name)s: %(message)s")

    if a.cmd == "dashboard":
        from .dashboard import serve
        serve(host=a.host, port=a.http_port, sim=a.sim or a.dash_sim, robot_port=a.port,
              open_browser=a.open_browser, exit_with_stdin=a.exit_with_stdin)
        return 0
    if a.cmd == "mcp":
        from .mcp_server import serve as serve_mcp
        serve_mcp(sim=a.sim or a.mcp_sim, port=a.port)
        return 0
    if a.cmd == "mcp-config":
        print(mcp_config(sim=a.sim or a.mcp_sim))
        return 0
    if a.cmd == "list":
        print("\n".join(BEHAVIORS))
        return 0
    if a.cmd in ("moves", "play"):
        return _moves_cmd(a, ReachyMini)
    if a.cmd in ("track", "snapshot"):
        return _vision_cmd(a, ReachyMini)
    with ReachyMini(port=a.port, sim=a.sim or getattr(a, "voice_sim", False)) as mini:
        if a.cmd == "status":
            print("board:", mini.board.port, "(simulated)" if mini.board.simulated else "")
            print("pulses:", mini.pulses)
            print("calibration:", mini.cal.path)
            return 0
        if a.cmd == "neutral":
            BEHAVIORS["neutral"](mini, 1.5)
        elif a.cmd == "pose":
            mini.goto_target(head=create_head_pose(a.x, a.y, a.z, a.roll, a.pitch, a.yaw),
                             antennas=np.radians([a.ant_r, a.ant_l]), body_yaw=np.radians(a.body_yaw), duration=a.duration)
        elif a.cmd == "do":
            for n in a.names:
                if n not in BEHAVIORS:
                    print(f"unknown behaviour {n!r}; try `reachy list`", file=sys.stderr)
                    return 2
                print("->", n)
                BEHAVIORS[n](mini)
        elif a.cmd == "say":
            from .voice import say
            say(mini, " ".join(a.text))
        elif a.cmd == "talk":
            from .voice import DEFAULT_MODEL, talk
            talk(mini, keyboard=a.keyboard, offline=a.offline, model=a.model or DEFAULT_MODEL, whisper_model=a.whisper)
        if mini.board_resets:
            print(f"WARNING: the servo board restarted {mini.board_resets}x (power dip?)", file=sys.stderr)
    return 0


def mcp_config(sim: bool = False, uv: str | None = None) -> str:
    """`reachy mcp-config`: an `mcpServers` JSON block running `reachy mcp` from this checkout.

    The same JSON goes into Claude Desktop's claude_desktop_config.json and into a file for
    Claude Code's `--mcp-config`. Paths are absolute: Claude Desktop starts servers with a
    minimal PATH and no working directory of ours. uv is named by the path `which` gives (not
    the symlink's target, which changes with every Homebrew upgrade).
    """
    import json
    import shutil
    from pathlib import Path

    repo = Path(__file__).resolve().parents[2]
    uv = uv or shutil.which("uv") or "uv"
    args = ["run", "--project", str(repo)]
    for extra in ("mcp", "voice", "vision", "moves"):
        args += ["--extra", extra]
    args += ["reachy", "mcp"] + (["--sim"] if sim else [])
    return json.dumps({"mcpServers": {"reachy": {"command": uv, "args": args}}}, indent=2)


def _moves_cmd(a, ReachyMini) -> int:
    """`reachy moves` and `reachy play`: Pollen's recorded moves (`reachy.moves`)."""
    import random

    from . import moves as M

    try:
        cat = M.catalog(a.library if a.cmd == "moves" else a.random)
    except ImportError:
        print("the moves are not downloaded; get them with: uv sync --extra moves", file=sys.stderr)
        return 2
    if a.cmd == "moves":
        width = max((len(m["name"]) for m in cat), default=0)
        for lib in M.LIBRARIES:
            rows = [m for m in cat if m["library"] == lib]
            if rows:
                print(f"{lib} ({len(rows)}):")
                for m in rows:
                    print(f"  {m['name']:<{width}}  {m['duration']:5.1f} s  {m['short']}")
        return 0
    if (a.name is None) == (a.random is None):
        print("say which move: `reachy play NAME` or `reachy play --random emotions`", file=sys.stderr)
        return 2
    if a.speed <= 0:
        print("--speed must be > 0", file=sys.stderr)
        return 2
    if a.random:
        if not cat:
            print(f"no {a.random} on disk", file=sys.stderr)
            return 2
        a.name = random.choice(cat)["name"]
    try:
        move = M.find(a.name)
    except KeyError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    print(f"-> {move.library}/{move.name} ({move.duration:.1f} s)")
    with ReachyMini(port=a.port, sim=a.sim or a.play_sim) as mini:
        M.play(mini, move, speed=a.speed, sound=not a.no_sound)
        if mini.board_resets:
            print(f"WARNING: the servo board restarted {mini.board_resets}x (power dip?)", file=sys.stderr)
    return 0


def _vision_cmd(a, ReachyMini) -> int:
    """`reachy track` and `reachy snapshot`: the robot camera (`reachy.vision`)."""
    try:
        from . import vision as V
        V._cv2()
    except ImportError as e:
        print(e, file=sys.stderr)
        return 2
    try:
        if a.cmd == "snapshot":
            f = V.snapshot(a.out, a.camera)
            print(f"saved {a.out} ({f.shape[1]}x{f.shape[0]}, upright)")
            return 0
        detector = V.make_detector(a.detector)
        ctl = V.LookController(V.TrackConfig(diag_fov_deg=a.fov))
        with V.Camera(a.camera) as cam, ReachyMini(port=a.port, sim=a.sim or a.track_sim) as mini:
            print(f"tracking with camera {cam.index} and {detector.name}; Ctrl-C to stop")
            st = V.track(mini, cam, detector, ctl, show=a.show, duration=a.duration)
            print(f"{st.frames} frames, a face in {st.with_face}")
            if mini.board_resets:
                print(f"WARNING: the servo board restarted {mini.board_resets}x (power dip?)", file=sys.stderr)
    except V.CameraError as e:
        print(f"camera: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
