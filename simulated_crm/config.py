"""
Configuration for the simulated CRM: timezone and technician roster.

Technician names are censored for the assignment. IDs are simple numeric
strings (``"1"``, ``"2"``, …). The CRM uses this roster to resolve a
technician by id when they have no appointments in the ingested data.
"""

from __future__ import annotations

from zoneinfo import ZoneInfo

# ---------------------------------------------------------------------------
# Timezone
# ---------------------------------------------------------------------------
# All appointment datetimes are interpreted/serialized in this timezone.
# Handles PDT/PST transitions automatically.
TZ = ZoneInfo("America/Los_Angeles")

# ---------------------------------------------------------------------------
# Technician Roster
# ---------------------------------------------------------------------------
# Censored technician roster for the assignment. IDs are plain numeric strings.
EMPLOYEES: list[dict[str, str]] = [
    {"id": "1", "name": "Andrew S."},
    {"id": "2", "name": "Alex K."},
    {"id": "3", "name": "Peter J."},
    {"id": "4", "name": "Jae Y."},
    {"id": "5", "name": "Ivan G."},
]

# Set of canonical first names for quick lookup.
EMPLOYEE_FIRST_NAMES = {emp["name"].split()[0] for emp in EMPLOYEES}

# Convenience lookups derived from the roster.
EMPLOYEE_ID_TO_NAME: dict[str, str] = {e["id"]: e["name"] for e in EMPLOYEES}
EMPLOYEE_NAME_TO_ID: dict[str, str] = {e["name"]: e["id"] for e in EMPLOYEES}
