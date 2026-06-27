"""
SimulatedCRM: a file-backed, thread-safe stand-in for a live CRM.

The CRM ingests a technician-keyed schedule JSON as its starting database
state, serves schedules over a date range, and accepts new appointments (with
an explanation of why they were placed). A single re-entrant lock guards every
public method so that, when the assignment's helper functions are used, the
stored data and per-technician ordering are always preserved.
"""

from __future__ import annotations

import threading
from datetime import date, datetime
from pathlib import Path

from .config import (
    EMPLOYEE_ID_TO_NAME,
    EMPLOYEE_NAME_TO_ID,
    TZ,
)
from .models import Appointment, AppointmentExplanation, EmployeeInfo, EmployeeSchedule
from .serialization import (
    dumps_schedules,
    loads_schedules,
    to_local,
)


class TechnicianNotFoundError(KeyError):
    """Raised when a technician cannot be resolved by name or id."""


def _parse_date(value: str | date | datetime) -> date:
    """Coerce a ``YYYY-MM-DD`` string (or date/datetime) into a ``date``."""
    if isinstance(value, datetime):
        return value.astimezone(TZ).date()
    if isinstance(value, date):
        return value
    return datetime.strptime(value, "%Y-%m-%d").date()


class SimulatedCRM:
    """In-memory CRM backed by a technician-keyed schedule file."""

    def __init__(self, schedule_path: str | Path | None = None):
        self._lock = threading.RLock()
        # Internal state: technician name -> sorted list of appointments.
        self._schedules: dict[str, list[Appointment]] = {}
        # Technician name -> EmployeeInfo (id + name).
        self._tech_info: dict[str, EmployeeInfo] = {}
        # Technician id -> name index (seeded from roster, augmented by data).
        self._id_to_name: dict[str, str] = dict(EMPLOYEE_ID_TO_NAME)

        if schedule_path is not None:
            self.ingest_schedule_file(schedule_path)

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------

    def ingest_schedule_file(self, path: str | Path) -> bool:
        """Load a technician-keyed schedule JSON as the CRM's entire state.

        Wipes any existing data and resets the CRM to mirror the file exactly.
        Returns ``True`` on success, ``False`` if the file is missing or
        malformed (no partial state is left behind on failure).
        """
        with self._lock:
            try:
                text = Path(path).read_text(encoding="utf-8")
                parsed = loads_schedules(text)
            except (OSError, ValueError) as exc:  # JSON / validation / IO errors
                # ValueError covers json.JSONDecodeError; pydantic raises
                # ValidationError which is a ValueError subclass.
                _ = exc
                return False
            except Exception:
                return False

            schedules: dict[str, list[Appointment]] = {}
            tech_info: dict[str, EmployeeInfo] = {}
            id_to_name: dict[str, str] = dict(EMPLOYEE_ID_TO_NAME)

            for tech_name, schedule in parsed.items():
                appts = sorted(
                    schedule.appointments, key=lambda a: a.scheduled_start
                )
                schedules[tech_name] = appts
                tech_info[tech_name] = EmployeeInfo(
                    id=schedule.employee_id, name=schedule.employee_name
                )
                if schedule.employee_id:
                    id_to_name[schedule.employee_id] = tech_name

            # Commit only after a fully successful parse.
            self._schedules = schedules
            self._tech_info = tech_info
            self._id_to_name = id_to_name
            return True

    # ------------------------------------------------------------------
    # Reads
    # ------------------------------------------------------------------

    def get_all_schedules(
        self, start: str | date, end: str | date
    ) -> dict[str, EmployeeSchedule]:
        """Return technician schedules within ``[start, end]`` (inclusive).

        Appointments are included if they overlap the window at all (so
        multi-day jobs surface in every day they touch). Returned objects are
        deep copies; mutating them does not affect CRM state.
        """
        start_d = _parse_date(start)
        end_d = _parse_date(end)

        with self._lock:
            result: dict[str, EmployeeSchedule] = {}
            for tech_name, appts in self._schedules.items():
                info = self._tech_info[tech_name]
                filtered = [
                    a.model_copy(deep=True)
                    for a in appts
                    if self._overlaps(a, start_d, end_d)
                ]
                result[tech_name] = EmployeeSchedule(
                    employee_id=info.id,
                    employee_name=info.name,
                    appointments=filtered,
                )
            return result

    def fetch_employee_schedule(
        self, start: str | date, end: str | date, tech: str | int
    ) -> EmployeeSchedule:
        """Return a single technician's schedule within ``[start, end]``.

        ``tech`` may be a technician name or an id. Raises
        :class:`TechnicianNotFoundError` if the technician cannot be resolved.
        """
        start_d = _parse_date(start)
        end_d = _parse_date(end)

        with self._lock:
            tech_name = self._resolve_tech_name(tech)
            info = self._tech_info[tech_name]
            appts = self._schedules.get(tech_name, [])
            filtered = [
                a.model_copy(deep=True)
                for a in appts
                if self._overlaps(a, start_d, end_d)
            ]
            return EmployeeSchedule(
                employee_id=info.id,
                employee_name=info.name,
                appointments=filtered,
            )

    # ------------------------------------------------------------------
    # Writes
    # ------------------------------------------------------------------

    def add_appointment(
        self,
        appointment: Appointment,
        explanation: AppointmentExplanation | str,
    ) -> None:
        """Add a new appointment (with its explanation) to the CRM.

        The appointment becomes visible in subsequent schedule reads and is
        inserted so the technician's appointments stay ordered earliest to
        latest. The original ingested JSON file is never modified.
        """
        if isinstance(explanation, str):
            explanation = AppointmentExplanation(text=explanation)

        with self._lock:
            stored = appointment.model_copy(
                update={
                    "scheduled_start": to_local(appointment.scheduled_start),
                    "scheduled_end": to_local(appointment.scheduled_end),
                    "explanation": explanation,
                }
            )

            tech_name = stored.employee_name
            if tech_name not in self._schedules:
                self._schedules[tech_name] = []
                self._tech_info[tech_name] = EmployeeInfo(
                    id=stored.employee_id, name=tech_name
                )
            if stored.employee_id:
                self._id_to_name[stored.employee_id] = tech_name

            appts = self._schedules[tech_name]
            appts.append(stored)
            # Stable sort keeps insertion order among equal start times.
            appts.sort(key=lambda a: a.scheduled_start)

    # ------------------------------------------------------------------
    # Export
    # ------------------------------------------------------------------

    def export_schedule_file(
        self, start: str | date, end: str | date, output_path: str | Path
    ) -> str:
        """Write ``get_all_schedules(start, end)`` to a ``.txt`` JSON file.

        Explanations are included so expected results can be diffed against an
        applicant's solution. Returns the written file path as a string.
        """
        with self._lock:
            schedules = self.get_all_schedules(start, end)
            text = dumps_schedules(schedules)

        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        return str(out)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _overlaps(appt: Appointment, start_d: date, end_d: date) -> bool:
        """True if the appointment touches the inclusive ``[start, end]`` window."""
        appt_start = to_local(appt.scheduled_start).date()
        appt_end = to_local(appt.scheduled_end).date()
        return appt_start <= end_d and appt_end >= start_d

    def _resolve_tech_name(self, tech: str | int) -> str:
        """Resolve a technician name or id to a canonical technician name."""
        # Direct name match against ingested data.
        if isinstance(tech, str) and tech in self._schedules:
            return tech

        # Direct name match against the roster (technician with no appts).
        if isinstance(tech, str) and tech in EMPLOYEE_NAME_TO_ID:
            return tech

        # Id-based resolution (string id, e.g. "5", or int, e.g. 5).
        tech_str = str(tech)
        if tech_str in self._id_to_name:
            return self._id_to_name[tech_str]

        raise TechnicianNotFoundError(
            f"Technician not found by name or id: {tech!r}"
        )
