"""Provide Event base classes for Z-Wave JS."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import logging
from typing import Literal

from pydantic import BaseModel, ValidationError

LOGGER = logging.getLogger(__package__)


class BaseEventModel(BaseModel):
    """Base model for an event."""

    source: Literal["controller", "driver", "node"]
    event: str

    @classmethod
    def from_dict(cls, data: dict) -> BaseEventModel:
        """Initialize from dict."""
        return cls(
            source=data["source"],
            event=data["event"],
        )


def validate_event_data(
    model: type[BaseEventModel], event: Event, logger: logging.Logger
) -> None:
    """Validate event data against its model without interrupting processing.

    Validation is a schema check only; callers keep using the raw event data, so
    a mismatch is reported instead of being raised. Raising here would propagate
    out of the client's listen loop and drop the connection.
    """
    try:
        model.from_dict(event.data)
    except ValidationError as err:
        # Leave out the input values: for node events they can be a full node dump
        logger.warning(
            "Received %s event data that does not match the expected schema: %s",
            event.type,
            err.errors(include_url=False, include_input=False),
        )
    except KeyError as err:
        logger.warning(
            "Received %s event data that is missing required key %s",
            event.type,
            err,
        )


@dataclass
class Event:
    """Represent an event."""

    type: str
    data: dict = field(default_factory=dict)


class EventBase:
    """Represent a Z-Wave JS base class for event handling models."""

    def __init__(self) -> None:
        """Initialize event base."""
        self._listeners: dict[str, list[Callable]] = {}

    def on(self, event_name: str, callback: Callable) -> Callable:
        """Register an event callback."""
        listeners: list = self._listeners.setdefault(event_name, [])
        listeners.append(callback)

        def unsubscribe() -> None:
            """Unsubscribe listeners."""
            if callback in listeners:
                listeners.remove(callback)

        return unsubscribe

    def once(self, event_name: str, callback: Callable) -> Callable:
        """Listen for an event exactly once."""

        def event_listener(data: dict) -> None:
            unsub()
            callback(data)

        unsub = self.on(event_name, event_listener)

        return unsub

    def emit(self, event_name: str, data: dict) -> None:
        """Run all callbacks for an event."""
        for listener in self._listeners.get(event_name, []).copy():
            try:
                listener(data)
            except Exception:  # pylint: disable=broad-exception-caught
                LOGGER.exception("Error handling event: %s", event_name)

    def _handle_event_protocol(self, event: Event) -> None:
        """Process an event based on event protocol."""
        handler = getattr(self, f"handle_{event.type.replace(' ', '_')}", None)
        if handler is None:
            LOGGER.debug("Received unknown event: %s", event)
            return
        handler(event)
