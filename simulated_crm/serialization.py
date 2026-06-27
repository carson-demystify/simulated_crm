"""
JSON (de)serialization for the technician-keyed schedule format.

The on-disk format is a top-level object keyed by technician name, each value
an ``EmployeeSchedule``. Appointments within each schedule are ordered earliest
to latest.

All datetimes are normalized to the configured timezone (:data:`config.TZ`) on
both parse and dump so ordering and exported output are consistent.
"""

from __future__ import annotations

import json
from datetime import datetime

from .config import TZ
from .models import Appointment, EmployeeSchedule


def to_local(dt: datetime) -> datetime:
    """Return ``dt`` as a timezone-aware datetime in the configured TZ.

    Naive datetimes are assumed to already be in the configured timezone.
    """
    if dt.tzinfo is None:
        return dt.replace(tzinfo=TZ)
    return dt.astimezone(TZ)


def _normalize_appointment(appt: Appointment) -> Appointment:
    """Return a copy of ``appt`` with datetimes normalized to local TZ."""
    updates: dict = {
        "scheduled_start": to_local(appt.scheduled_start),
        "scheduled_end": to_local(appt.scheduled_end),
    }
    if appt.explanation is not None and appt.explanation.created_at is not None:
        updates["explanation"] = appt.explanation.model_copy(
            update={"created_at": to_local(appt.explanation.created_at)}
        )
    return appt.model_copy(update=updates)


def normalize_schedule(schedule: EmployeeSchedule) -> EmployeeSchedule:
    """Return a copy of ``schedule`` with all appointment datetimes localized."""
    return schedule.model_copy(
        update={
            "appointments": [
                _normalize_appointment(a) for a in schedule.appointments
            ]
        }
    )


def parse_schedules(raw: dict) -> dict[str, EmployeeSchedule]:
    """Validate a technician-keyed mapping into ``EmployeeSchedule`` models.

    Raises ``ValueError``/``pydantic.ValidationError`` on malformed input.
    """
    if not isinstance(raw, dict):
        raise ValueError("Schedule JSON must be an object keyed by technician name")

    schedules: dict[str, EmployeeSchedule] = {}
    for tech_name, sched_raw in raw.items():
        schedule = EmployeeSchedule.model_validate(sched_raw)
        schedules[tech_name] = normalize_schedule(schedule)
    return schedules


def loads_schedules(text: str) -> dict[str, EmployeeSchedule]:
    """Parse a JSON string into technician-keyed ``EmployeeSchedule`` models."""
    return parse_schedules(json.loads(text))


def schedules_to_jsonable(schedules: dict[str, EmployeeSchedule]) -> dict:
    """Convert schedules into a JSON-serializable, technician-keyed dict."""
    return {
        tech_name: normalize_schedule(schedule).model_dump(mode="json")
        for tech_name, schedule in schedules.items()
    }


def dumps_schedules(schedules: dict[str, EmployeeSchedule], *, indent: int = 2) -> str:
    """Serialize technician-keyed schedules into a JSON string."""
    return json.dumps(
        schedules_to_jsonable(schedules), indent=indent, ensure_ascii=False
    )
