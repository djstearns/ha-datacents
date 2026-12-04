"""Tests for Sun event condition mapping."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest
from homeassistant.core import State

from custom_components.datacents import _sun_event_condition
from custom_components.datacents.const import SUN_EVENT_CONDITIONS


@pytest.mark.parametrize(("entity_id", "condition"), SUN_EVENT_CONDITIONS.items())
def test_sun_event_condition_is_returned_after_event_passes(
    entity_id: str, condition: str
) -> None:
    """Each elapsed Sun event maps to its configured weather condition."""
    now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
    old_state = State(entity_id, "2026-12-04T11:00:00+00:00")
    new_state = State(entity_id, "2026-12-05T11:00:00+00:00")

    assert _sun_event_condition(entity_id, old_state, new_state, now) == condition


def test_sun_event_condition_ignores_initial_and_future_states() -> None:
    """Initial sensor state and events that have not passed are not published."""
    now = datetime(2026, 12, 4, 12, tzinfo=timezone.utc)
    entity_id = "sensor.sun_next_dawn"
    future_state = State(entity_id, "2026-12-05T11:00:00+00:00")

    assert _sun_event_condition(entity_id, None, future_state, now) is None
    assert (
        _sun_event_condition(
            entity_id,
            future_state,
            State(entity_id, "2026-12-06T11:00:00+00:00"),
            now,
        )
        is None
    )
