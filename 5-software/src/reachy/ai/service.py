"""AI mode as one switch: the bus, the presence engine (reflexes), the brain, the hub and the
controller, wired together.

    svc = AIService(ctl, settings, hub_get, camera)
    unsubscribe = svc.subscribe(print)     # every bus event + the brain's (reply, action, ...)
    svc.start(brain=True)                  # NoKey without a key; brain=False: reflexes only
    svc.state()                            # for GET /api/ai/state
    svc.stop()

Everything hardware- or network-facing is injectable (bus, presence and provider factories),
so tests run with fakes.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from .brain import Brain, CostGuard
from .providers import make_provider

log = logging.getLogger("reachy.ai.service")

Emit = Callable[[dict], None]


class PresenceUnavailable(RuntimeError):
    """The presence engine could not be built (missing module or hardware)."""


def _default_bus():
    from .bus import EventBus

    return EventBus()


def _default_presence(ctl, bus, camera_factory, hub, settings, **kw):
    try:
        from .presence import PresenceEngine
    except ImportError as e:
        raise PresenceUnavailable(f"the presence engine is not available: {e}") from e
    return PresenceEngine(ctl, bus, camera_factory, hub, settings, **kw)


class AIService:
    def __init__(self, ctl, settings, hub_get: Callable[[], object], camera=None, *,
                 bus_factory: Callable[[], object] = _default_bus,
                 presence_factory=_default_presence,
                 provider_factory=make_provider,
                 brain_factory=Brain,
                 guard: CostGuard | None = None,
                 moves: Callable[[], list[dict]] | None = None,
                 presence_kw: dict | None = None):
        self.ctl = ctl
        self.settings = settings
        self._hub_get = hub_get
        self.camera = camera
        self._bus_factory = bus_factory
        self._presence_factory = presence_factory
        self._provider_factory = provider_factory
        self._brain_factory = brain_factory
        self.guard = guard or CostGuard(settings)
        self._moves = moves
        self._presence_kw = presence_kw or {}
        self.bus = None
        self.presence = None
        self.brain: Brain | None = None
        self._unsubs: list[Callable[[], None]] = []
        self._subs: list[Emit] = []
        self._subs_lock = threading.Lock()
        self._lock = threading.RLock()

    # --- events ---------------------------------------------------------------------------
    def subscribe(self, emit: Emit) -> Callable[[], None]:
        """Every event while AI mode runs; first a `state` snapshot."""
        with self._subs_lock:
            self._subs.append(emit)
        try:
            emit({"type": "state", "state": self.state(), "t": time.time()})
        except Exception:
            log.exception("ai event subscriber failed")

        def unsubscribe():
            with self._subs_lock:
                if emit in self._subs:
                    self._subs.remove(emit)
        return unsubscribe

    def _forward(self, ev: dict) -> None:
        with self._subs_lock:
            subs = list(self._subs)
        for s in subs:
            try:
                s(ev)
            except Exception:
                log.exception("ai event subscriber failed")

    def _publish(self, ev: dict) -> None:
        if self.bus is not None:
            self.bus.publish(ev)

    # --- start / stop ---------------------------------------------------------------------
    @property
    def running(self) -> bool:
        return self.presence is not None

    @property
    def brain_on(self) -> bool:
        return self.brain is not None and self.brain.running

    def start(self, brain: bool = True) -> None:
        """Start AI mode (idempotent; switches the brain on or off if already running).

        Raises providers.NoKey / ComingSoon (nothing is started) or PresenceUnavailable."""
        with self._lock:
            provider = self._provider_factory(self.settings) if brain and not self.brain_on else None
            if not self.running:
                bus = self._bus_factory()
                self._unsubs = [bus.subscribe(self._forward)]
                try:
                    presence = self._presence_factory(self.ctl, bus, self.camera, self._hub_get(), self.settings,
                                                      **self._presence_kw)
                    presence.start()
                except Exception:
                    for u in self._unsubs:
                        u()
                    self._unsubs = []
                    raise
                self.bus, self.presence = bus, presence
            if brain and not self.brain_on:
                self._start_brain(provider)
            elif not brain and self.brain is not None:
                self._stop_brain()

    def _start_brain(self, provider) -> None:
        kw = {"guard": self.guard}
        if self._moves is not None:
            kw["moves"] = self._moves
        b = self._brain_factory(self.settings, provider, self.presence, self.ctl, self._speak, self._publish, **kw)
        self._brain_unsub = self.bus.subscribe(b.handle)
        b.start()
        self.brain = b

    def _stop_brain(self) -> None:
        b, self.brain = self.brain, None
        if b is None:
            return
        unsub = getattr(self, "_brain_unsub", None)
        if unsub:
            unsub()
        b.stop()

    def stop(self) -> None:
        with self._lock:
            self._stop_brain()
            p, self.presence = self.presence, None
            if p is not None:
                try:
                    p.stop()
                except Exception:
                    log.exception("presence stop failed")
            for u in self._unsubs:
                u()
            self._unsubs = []
            self.bus = None
        self._forward({"type": "state", "state": self.state(), "t": time.time()})

    # --- speaking -------------------------------------------------------------------------
    def _speak(self, text: str, stop: threading.Event) -> None:
        self._hub_get().say(text, voice=self.settings.get("voice") or None, stop=stop)

    # --- state ----------------------------------------------------------------------------
    def state(self) -> dict:
        p, b = self.presence, self.brain

        def attr(name, default=None):
            try:
                return getattr(p, name, default) if p is not None else default
            except Exception:
                return default

        try:
            people = list(p.people()) if p is not None else []
        except Exception:
            people = []
        return {
            "running": self.running,
            "brain": self.brain_on,
            "presence": attr("state", "off") if p is not None else "off",
            "people": people,
            "following": attr("following"),
            "camera": bool(attr("camera_on", False)),
            "listening": bool(attr("listening", False)),
            "last_heard": attr("last_heard"),  # asleep: the last thing whisper heard, its name score
            "speaking": bool(b is not None and b.speaking) or bool(attr("speaking", False)),
            "turns_today": self.guard.turns_today,
            "cost_today": self.guard.cost_today,
            "model": self.settings.get("model"),
            "reply_mode": self.settings.get("reply_mode"),
        }


__all__ = ["AIService", "PresenceUnavailable"]
