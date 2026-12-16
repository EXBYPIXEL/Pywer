"""Core event definitions, priority levels, and listener decorators."""

from enum import IntEnum
from typing import Callable, Any


class EventPriority(IntEnum):
    """Execution priority levels for event handlers.

    Values match PocketMine/Bukkit exactly (``LOWEST = 5 ... MONITOR = 0``) and the
    dispatcher iterates from the highest value to the lowest, so handlers still run
    ``LOWEST -> LOW -> NORMAL -> HIGH -> HIGHEST -> MONITOR``. Matching the numeric
    values means plugin code that compares priorities behaves the same here as it
    does on PocketMine.
    """

    LOWEST = 5
    LOW = 4
    NORMAL = 3
    HIGH = 2
    HIGHEST = 1
    MONITOR = 0


class Cancellable:
    """Mixin for events that can be prevented by event listeners."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._cancelled = False

    def cancel(self) -> None:
        """Cancels the event."""
        self._cancelled = True

    def uncancel(self) -> None:
        """Un-cancels the event."""
        self._cancelled = False

    @property
    def is_cancelled(self) -> bool:
        """Returns True if the event has been cancelled."""
        return self._cancelled


class Event:
    """Base class for all world and server events."""

    def __init__(self) -> None:
        pass

    @property
    def event_name(self) -> str:
        """Name of the event class."""
        return self.__class__.__name__


class Listener:
    """Marker class for event listener containers."""

    pass


def listen(
    event_or_priority: Any = None,
    priority: EventPriority = EventPriority.NORMAL,
    handle_cancelled: bool = False,
    ignore_cancelled: Any = None,
) -> Callable:
    """Decorator to mark a method on a Listener class as an event handler.

    ``handle_cancelled`` mirrors PocketMine: when True the handler still runs for an
    event that has already been cancelled. ``ignore_cancelled`` is accepted as a
    backwards-compatible alias with the opposite meaning.
    """
    event_cls = None
    if isinstance(event_or_priority, type) and issubclass(event_or_priority, Event):
        event_cls = event_or_priority
    elif isinstance(event_or_priority, (EventPriority, int)):
        priority = EventPriority(event_or_priority)
    if ignore_cancelled is not None:
        handle_cancelled = not bool(ignore_cancelled)

    def decorator(fn: Callable) -> Callable:
        fn._listener_meta = {
            "event_cls": event_cls,
            "priority": EventPriority(priority),
            "handle_cancelled": bool(handle_cancelled),
        }
        return fn

    return decorator
