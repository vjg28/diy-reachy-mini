"""Small expressions while speaking, when the model chose no motion itself (a safety net).

    rules = ExpressionRules()
    rules.on_sentence("Do you like bread?", model_moved=False)  -> ("tilt", {...}) or None
    rules.on_reply_end(model_moved=False)                         -> ("nod", {...}) or None

Rules: a question -> a gentle head tilt; "!" or an excited word -> one small antenna wiggle;
the end of a reply -> a small nod. Never when the model moved during the reply, and at most
one expression every `min_gap_s`, so the robot does not fidget.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable

EXCITED = re.compile(r"\b(wow|amazing|awesome|great|fantastic|wonderful|yay|hooray|love|welcome|"
                     r"brilliant|exciting|congratulations|delicious|lovely)\b", re.I)

# small amplitudes: a hint of a gesture, not a performance
TILT = ("tilt", {"amp_deg": 7.0, "hold": 0.4})
WIGGLE = ("antennas_happy", {"times": 1, "amp_deg": 18.0})
NOD = ("nod", {"times": 1, "amp_deg": 5.0})

Expression = tuple[str, dict]


class ExpressionRules:
    def __init__(self, min_gap_s: float = 4.0, clock: Callable[[], float] = time.monotonic):
        self.min_gap_s = min_gap_s
        self.clock = clock
        self._last = -1e9
        self._side = 1

    def _fire(self, expr: Expression) -> Expression | None:
        now = self.clock()
        if now - self._last < self.min_gap_s:
            return None
        self._last = now
        name, kw = expr
        kw = dict(kw)
        if name == "tilt":
            kw["side"] = self._side
            self._side = -self._side  # alternate, so two questions don't lean the same way
        return name, kw

    def on_sentence(self, text: str, model_moved: bool) -> Expression | None:
        if model_moved:
            return None
        t = text.strip()
        if t.endswith("?"):
            return self._fire(TILT)
        if t.endswith("!") or EXCITED.search(t):
            return self._fire(WIGGLE)
        return None

    def on_reply_end(self, model_moved: bool) -> Expression | None:
        if model_moved:
            return None
        return self._fire(NOD)


__all__ = ["ExpressionRules", "EXCITED", "NOD", "TILT", "WIGGLE"]
