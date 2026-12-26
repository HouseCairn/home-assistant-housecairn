"""The calendar of a home: its open tasks, each an all-day event on its due date.

One calendar per home, read only. Each open occurrence with a date is an event of that
day, titled with the task and described with its room. Housecairn creates the next
occurrence of a repeating task only when the previous one is done, so the calendar shows
the next one of each task, not the ones after. Tasks without a date are not in it (they
are in the to-do list), and a task marked done leaves it.
"""

from __future__ import annotations

import datetime
import logging

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .api import (
    HouseCairnAuthError,
    HouseCairnConnectionError,
    HouseCairnError,
    HouseCairnHomeLockedError,
    HouseCairnNotFoundError,
    HouseCairnScopeError,
    Occurrence,
)
from .const import DOMAIN
from .coordinator import HouseCairnConfigEntry, HouseCairnCoordinator
from .entity import HouseCairnEntity

_LOGGER = logging.getLogger(__name__)

# Coordinator-based: updates are centralised, nothing to limit per entity.
PARALLEL_UPDATES = 0

_ONE_DAY = datetime.timedelta(days=1)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HouseCairnConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """One calendar per home."""
    async_add_entities([HouseCairnCalendar(entry.runtime_data)])


class HouseCairnCalendar(HouseCairnEntity, CalendarEntity):
    """The dated open tasks of a home, as all-day events."""

    _attr_translation_key = "tasks"

    def __init__(self, coordinator: HouseCairnCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.home_id}_calendar"

    @property
    def event(self) -> CalendarEvent | None:
        """The next task: the first one due today or later, from the last update."""
        row = self.coordinator.data.next_due
        if row is None:
            return None
        return _event(row, self.coordinator.data.rooms)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime.datetime, end_date: datetime.datetime
    ) -> list[CalendarEvent]:
        """The tasks due in the range, read from Housecairn at the time of the request."""
        # The range ends at `end_date`, excluded: the last day is the one before it.
        first = dt_util.as_local(start_date).date()
        last = dt_util.as_local(end_date - datetime.timedelta(microseconds=1)).date()
        coordinator = self.coordinator
        try:
            rows = await coordinator.client.open_between(coordinator.home_id, first, last)
            rooms = await coordinator.async_room_names(rows.items)
        except HouseCairnError as exc:
            raise _error(coordinator, exc) from exc
        if not rows.complete:
            _LOGGER.warning("The calendar is cut: too many tasks in this range")
        return [_event(row, rooms) for row in rows.items if row.due_on is not None]


def _event(row: Occurrence, rooms: dict[str, str]) -> CalendarEvent:
    """An all-day event; its end is the day after, as Home Assistant wants it."""
    assert row.due_on is not None  # noqa: S101 - callers only pass dated rows
    return CalendarEvent(
        start=row.due_on,
        end=row.due_on + _ONE_DAY,
        summary=row.task_title,
        description=rooms.get(row.room) if row.room else None,
        uid=row.id,
    )


def _error(coordinator: HouseCairnCoordinator, error: HouseCairnError) -> HomeAssistantError:
    """The error Home Assistant shows when the range could not be read."""
    if isinstance(error, (HouseCairnAuthError, HouseCairnScopeError, HouseCairnNotFoundError)):
        coordinator.config_entry.async_start_reauth(coordinator.hass)
        return HomeAssistantError(translation_domain=DOMAIN, translation_key="auth_failed")
    if isinstance(error, HouseCairnHomeLockedError):
        coordinator.provider_missing = True
        coordinator.config_entry.async_start_reauth(coordinator.hass)
        return HomeAssistantError(translation_domain=DOMAIN, translation_key="sso_required")
    if isinstance(error, HouseCairnConnectionError):
        return HomeAssistantError(translation_domain=DOMAIN, translation_key="cannot_connect")
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="unexpected_response",
        translation_placeholders={"error": str(error)},
    )
