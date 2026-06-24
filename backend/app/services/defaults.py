"""Apply default location (India) and timeframe (previous Indian FY).

Supports sticky defaults: if an earlier turn in this conversation mentioned
a location or timeframe, that value is inherited rather than falling back
to the system default.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from app.services.conversation_store import StoredMessage
from app.services.nlp_enricher import EnrichedQuery
from app.utils.financial_year import previous_fy


DEFAULT_LOCATION = "India"


@dataclass(frozen=True)
class AppliedDefaults:
    location: str
    location_was_default: bool
    location_from_history: bool
    timeframe: str
    timeframe_was_default: bool
    timeframe_from_history: bool


def _most_recent_entity(history: list[StoredMessage], label: str) -> str | None:
    """Walk history newest-first looking for an entity of the given label."""
    for msg in reversed(history):
        values = msg.entities.get(label, [])
        if values:
            return values[0]
    return None


def resolve_defaults(
    query: EnrichedQuery,
    history: list[StoredMessage] | None = None,
    today: date | None = None,
) -> AppliedDefaults:
    """Resolve in priority order: current question -> conversation history -> system default."""
    history = history or []

    # Location
    if query.has("location"):
        location, was_default, from_history = query.first("location"), False, False
    elif (hist := _most_recent_entity(history, "location")):
        location, was_default, from_history = hist, False, True
    else:
        location, was_default, from_history = DEFAULT_LOCATION, True, False

    # Timeframe
    if query.has("timeframe"):
        timeframe, tf_was_default, tf_from_history = query.first("timeframe"), False, False
    elif (hist := _most_recent_entity(history, "timeframe")):
        timeframe, tf_was_default, tf_from_history = hist, False, True
    else:
        fy = previous_fy(today)
        timeframe = f"{fy.label} ({fy.date_range})"
        tf_was_default, tf_from_history = True, False

    return AppliedDefaults(
        location=location,
        location_was_default=was_default,
        location_from_history=from_history,
        timeframe=timeframe,
        timeframe_was_default=tf_was_default,
        timeframe_from_history=tf_from_history,
    )