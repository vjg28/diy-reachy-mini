"""What the desktop apps (`packaging/`) rely on: the Windows speech fallback, the stdin stop."""

from __future__ import annotations

import base64
import io
import sys
import time
import types

from reachy import audio
from reachy.dashboard import _stop_on_stdin_eof


def _decoded_script(cmd: list[str]) -> str:
    return base64.b64decode(cmd[cmd.index("-EncodedCommand") + 1]).decode("utf-16-le")


def test_windows_say_command_carries_text_safely():
    text = "It's 5 o'clock; \"quotes\" & $dollars"
    cmd = audio.windows_say_command(text, rate=170, voice="Microsoft Zira Desktop")
    assert cmd[0] == "powershell"
    script = _decoded_script(cmd)
    assert "System.Speech" in script and "$s.Rate = 0;" in script
    b64 = [p.split("'")[1] for p in script.split("FromBase64String(")[1:]]
    assert [base64.b64decode(v).decode() for v in b64] == ["Microsoft Zira Desktop", text]


def test_windows_rate_is_clamped():
    assert "$s.Rate = 10;" in _decoded_script(audio.windows_say_command("hi", rate=900))
    assert "$s.Rate = -10;" in _decoded_script(audio.windows_say_command("hi", rate=-100))


def test_say_command_uses_sapi_on_windows(monkeypatch):
    monkeypatch.setattr(sys, "platform", "win32")
    assert audio.say_command("hi", "USB PnP Sound Device")[0] == "powershell"
    monkeypatch.setattr(sys, "platform", "darwin")
    assert audio.say_command("hi", None)[0] == "say"


def test_server_stops_when_stdin_closes(monkeypatch):
    monkeypatch.setattr(sys, "stdin", types.SimpleNamespace(buffer=io.BytesIO(b"")))
    server = types.SimpleNamespace(should_exit=False)
    _stop_on_stdin_eof(server)
    end = time.monotonic() + 5
    while not server.should_exit and time.monotonic() < end:
        time.sleep(0.01)
    assert server.should_exit
