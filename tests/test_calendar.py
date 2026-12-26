"""The calendar of a home: its open tasks, each an all-day event."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import aiohttp
import pytest
from homeassistant.config_entries import SOURCE_REAUTH
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.housecairn.const import DOMAIN

from .conftest import API, DAY, HOME_ID, TOKEN, load

CALENDAR = "calendar.main_house_tasks"
OCCURRENCES = f"{API}/homes/{HOME_ID}/occurrences/"
# The two weeks the tests read, as Home Assistant asks for them: the end is excluded.
FROM = "2026-11-09T00:00:00"
TO = "2026-11-16T00:00:00"
# What the integration asks of Housecairn for them: the last day is the 15th.
RANGE = {
    "status": "open",
    "due_after": "2026-11-09",
    "due_before": "2026-11-15",
    "include_hidden": "true",
}


@pytest.fixture
def range_params() -> dict[str, str]:
    """The query the integration is expected to send for the range of the test."""
    return RANGE


@pytest.fixture
def range_answer() -> dict[str, Any]:
    """What Housecairn answers for that range (override to change it): a captured answer."""
    return load("todo_upcoming")


@pytest.fixture
def calendar_api(
    aioclient_mock: AiohttpClientMocker,
    range_params: dict[str, str],
    range_answer: dict[str, Any],
) -> None:
    """The answer for the range, registered before the others.

    The mocker serves the first answer whose parameters are all in the request, and the
    list the to-do list reads (`due_after` alone) would also match a request with a
    `due_before`: the range comes first so that it is the one served.
    """
    if "exc" in range_answer:
        aioclient_mock.get(OCCURRENCES, params=range_params, exc=range_answer["exc"])
    else:
        aioclient_mock.get(
            OCCURRENCES,
            params=range_params,
            status=range_answer["status"],
            json=range_answer["body"],
        )


async def _events(
    hass: HomeAssistant, start: str = FROM, end: str = TO, entity: str = CALENDAR
) -> list[dict[str, Any]]:
    response = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": entity, "start_date_time": start, "end_date_time": end},
        blocking=True,
        return_response=True,
    )
    events: list[dict[str, Any]] = response[entity]["events"]
    return events


def _gets(aioclient_mock: AiohttpClientMocker, **params: str) -> list[dict[str, str]]:
    """The queries sent to the occurrence list that carry all of `params`."""
    queries = [
        dict(url.query)
        for method, url, _data, _headers in aioclient_mock.mock_calls
        if method.lower() == "get" and url.path.endswith("/occurrences/")
    ]
    return [query for query in queries if params.items() <= query.items()]


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
async def test_events_are_the_open_tasks_due_in_the_range(
    hass: HomeAssistant, setup_entry: Callable[[], Any], aioclient_mock: AiohttpClientMocker
) -> None:
    await setup_entry()

    events = await _events(hass)

    # All-day events: a date, and the day after as the end. The room is the description.
    assert [(e["summary"], e["start"], e["end"], e.get("description")) for e in events] == [
        ("Change the ventilation filter", "2026-11-09", "2026-11-10", None),
        ("Descale the kettle", "2026-11-09", "2026-11-10", "Kitchen"),
        ("Service the garage door", "2026-11-14", "2026-11-15", "Garage"),
        ("Bleed the radiators", "2026-11-19", "2026-11-20", None),
        ("Check the water softener", "2026-12-08", "2026-12-09", None),
        ("Clean the gutters", "2026-12-09", "2026-12-10", None),
    ]
    # The range ends on the 16th at midnight, excluded: Housecairn is asked up to the 15th,
    # and with the hidden tasks (a calendar shows what is planned).
    assert len(_gets(aioclient_mock, **RANGE)) == 1


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
@pytest.mark.parametrize(
    "range_params",
    [{"status": "open", "due_after": "2026-11-08", "due_before": "2026-11-15"}],
)
async def test_the_range_is_asked_as_dates_of_the_time_zone_of_home_assistant(
    hass: HomeAssistant, setup_entry: Callable[[], Any]
) -> None:
    await hass.config.async_set_time_zone("Europe/Paris")
    await setup_entry()

    # 23:30 in Paris on the 8th is still the 8th, whatever the day in UTC. The mock
    # answers only a request for these two dates: an other one fails the call.
    assert len(await _events(hass, "2026-11-08T23:30:00", "2026-11-15T23:30:00")) == 6


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
async def test_the_state_is_the_task_of_the_day(
    hass: HomeAssistant, setup_entry: Callable[[], Any]
) -> None:
    await setup_entry()

    state = hass.states.get(CALENDAR)

    assert state is not None
    # The next open task, today included: the ventilation filter is due today (the 9th).
    assert state.state == STATE_ON
    assert state.attributes["message"] == "Change the ventilation filter"
    assert state.attributes["all_day"] is True
    assert state.attributes["start_time"].startswith("2026-11-09")


@pytest.fixture
def no_upcoming(aioclient_mock: AiohttpClientMocker) -> None:
    """Nothing is planned from today on (registered before the others, see calendar_api)."""
    aioclient_mock.get(
        OCCURRENCES,
        params={"status": "open", "due_after": DAY, "include_hidden": "true"},
        json={"next": None, "previous": None, "results": []},
    )


@pytest.mark.usefixtures("no_upcoming", "mock_todo_api")
async def test_nothing_planned_is_no_event(
    hass: HomeAssistant, setup_entry: Callable[[], Any]
) -> None:
    await setup_entry()

    state = hass.states.get(CALENDAR)

    assert state is not None
    assert state.state == STATE_OFF
    assert "message" not in state.attributes


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
@pytest.mark.parametrize("write_token", [False])
async def test_a_read_only_token_has_the_calendar(
    hass: HomeAssistant, setup_entry: Callable[[], Any]
) -> None:
    await setup_entry()

    assert len(await _events(hass)) == 6


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
async def test_the_calendar_belongs_to_the_device_of_the_home(
    hass: HomeAssistant,
    setup_entry: Callable[[], Any],
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
) -> None:
    entry = await setup_entry()

    registered = entity_registry.async_get(CALENDAR)

    assert registered is not None
    assert registered.unique_id == f"{HOME_ID}_calendar"
    device = device_registry.async_get_device_by_identifier((DOMAIN, HOME_ID), entry.entry_id)
    assert device is not None
    assert registered.device_id == device.id


def _room_reads(aioclient_mock: AiohttpClientMocker) -> int:
    return sum(1 for _m, url, _d, _h in aioclient_mock.mock_calls if url.path.endswith("/rooms/"))


def _with_a_new_room() -> dict[str, Any]:
    """The garage door is now in a room that did not exist at the last update."""
    answer = load("todo_upcoming")
    answer["body"]["results"][2]["room"] = "11111111-2222-4333-8444-555555555555"
    return answer


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
@pytest.mark.parametrize("range_answer", [_with_a_new_room()])
async def test_rooms_are_read_again_when_a_task_is_in_an_unknown_one(
    hass: HomeAssistant, setup_entry: Callable[[], Any], aioclient_mock: AiohttpClientMocker
) -> None:
    await setup_entry()
    before = _room_reads(aioclient_mock)

    events = await _events(hass)

    assert _room_reads(aioclient_mock) == before + 1
    # The room is not in the answer either: no description rather than a wrong one.
    assert events[2]["summary"] == "Service the garage door"
    assert "description" not in events[2]


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
async def test_rooms_are_not_read_again_while_every_room_is_known(
    hass: HomeAssistant, setup_entry: Callable[[], Any], aioclient_mock: AiohttpClientMocker
) -> None:
    await setup_entry()
    before = _room_reads(aioclient_mock)

    await _events(hass)

    assert _room_reads(aioclient_mock) == before


@pytest.mark.usefixtures("calendar_api", "mock_todo_api")
@pytest.mark.parametrize(
    ("range_answer", "key"),
    [
        ({"exc": aiohttp.ClientConnectionError()}, "cannot_connect"),
        ({"status": 500, "body": {}}, "unexpected_response"),
    ],
)
async def test_api_errors_are_reported(
    hass: HomeAssistant, setup_entry: Callable[[], Any], key: str
) -> None:
    await setup_entry()

    with pytest.raises(HomeAssistantError) as raised:
        await _events(hass)

    assert raised.value.translation_key == key
    assert TOKEN not in str(raised.value)
    # The calendar itself, made from the last update, is still there.
    state = hass.states.get(CALENDAR)
    assert state is not None
    assert state.state != STATE_UNAVAILABLE


@pytest.mark.usefixtures("calendar_api", "mock_todo_api", "no_token_in_logs")
@pytest.mark.parametrize(
    ("range_answer", "key", "provider_missing"),
    [
        (load("complete_invalid_token"), "auth_failed", False),
        (load("occurrences_locked"), "sso_required", True),
    ],
)
async def test_a_refused_token_starts_reauthentication(
    hass: HomeAssistant,
    setup_entry: Callable[[], Any],
    key: str,
    provider_missing: bool,
) -> None:
    entry = await setup_entry()

    with pytest.raises(HomeAssistantError) as raised:
        await _events(hass)

    assert raised.value.translation_key == key
    assert entry.runtime_data.provider_missing is provider_missing
    flows = hass.config_entries.flow.async_progress()
    assert [(f["handler"], f["context"]["source"]) for f in flows] == [(DOMAIN, SOURCE_REAUTH)]
    assert flows[0]["context"]["entry_id"] == entry.entry_id
