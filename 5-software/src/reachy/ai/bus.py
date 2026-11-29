"""The AI mode's event bus: presence, the brain and the app talk through it (docs/ai-mode.md).

    bus = EventBus()
    unsubscribe = bus.subscribe(lambda ev: print(ev["type"], ev))
    bus.publish({"type": "presence", "state": "idle"})   # gets "t" (time.time()) if it has none
    unsubscribe()

Delivery is synchronous, in the publisher's thread, in publish order per publisher. Subscribers
must return quickly (put the event on their own queue or loop); one that raises is logged and
the others still get the event. Thread-safe: publish and subscribe from any thread.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from collections.abc import Callable

log = logging.getLogger("reachy.ai.bus")

Event = dict
Subscriber = Callable[[Event], None]


class EventBus:
    def __init__(self, history: int = 200, clock: Callable[[], float] = time.time):
        self._lock = threading.Lock()
        self._subs: list[Subscriber] = []
        self._recent: deque = deque(maxlen=history)
        self._clock = clock

    def publish(self, event: Event) -> Event:
        """Send `event` (a dict with "type") to every subscriber. Returns the event as sent."""
        if not isinstance(event, dict) or not event.get("type"):
            raise ValueError("an event is a dict with a 'type'")
        ev = dict(event)
        ev.setdefault("t", self._clock())
        with self._lock:
            subs = list(self._subs)
            self._recent.append(ev)
        for fn in subs:
            try:
                fn(ev)
            except Exception:
                log.exception("event subscriber failed on %s", ev.get("type"))
        return ev

    def subscribe(self, fn: Subscriber) -> Callable[[], None]:
        """Call `fn(event)` for every event from now on. Returns the unsubscribe function."""
        with self._lock:
            self._subs.append(fn)

        def unsubscribe() -> None:
            with self._lock:
                if fn in self._subs:
                    self._subs.remove(fn)

        return unsubscribe

    def recent(self, n: int | None = None, type: str | None = None) -> list[Event]:
        """The last events (oldest first), optionally of one type: for late joiners and tests."""
        with self._lock:
            evs = list(self._recent)
        if type is not None:
            evs = [e for e in evs if e["type"] == type]
        return evs if n is None else evs[-n:]

    @property
    def subscribers(self) -> int:
        with self._lock:
            return len(self._subs)


__all__ = ["Event", "EventBus"]
