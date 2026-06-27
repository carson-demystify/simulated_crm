# Simulated CRM

A file-backed, thread-safe stand-in for a live CRM, provided as a test  
harness for the scheduler assignment. It loads a starting schedule from  
a JSON file, serves technician schedules over a date range, and accepts new  
appointments (each with an explanation of why it was placed).

The CRM keeps all state in memory behind a mutex. It never modifies the source
JSON file — added appointments live only inside the running CRM instance.

Technician names are censored and IDs are simple numeric strings (`"1"` through
`"5"`). Each id maps to exactly one name in `simulated_crm/config.py` — schedule
data and `Appointment` objects must use matching id/name pairs from that roster.

## Install

```bash
pip install -r requirements.txt
```

Requires Python 3.10+.

## Quick start

```python
from datetime import datetime
from simulated_crm import SimulatedCRM, Appointment, AppointmentExplanation
from simulated_crm.config import TZ, EMPLOYEE_NAME_TO_ID

# Ingest a starting schedule (wipes and resets all CRM state).
crm = SimulatedCRM()
assert crm.ingest_schedule_file("data/starting_schedule_1.json") is True

# Read all schedules in a date window (keyed by technician name).
schedules = crm.get_all_schedules("2026-03-25", "2026-03-27")
for name, schedule in schedules.items():
    print(name, schedule.employee_id, len(schedule.appointments))

# Look up a technician by name or numeric id (id "5" = "Ivan G.").
ivan_g = crm.fetch_employee_schedule("2026-03-25", "2026-03-27", "Ivan G.")
ivan_g_by_id = crm.fetch_employee_schedule("2026-03-25", "2026-03-27", "5")
ivan_g_by_int = crm.fetch_employee_schedule("2026-03-25", "2026-03-27", 5)

alex_k = crm.fetch_employee_schedule("2026-03-25", "2026-03-25", "Alex K.")
alex_k_by_id = crm.fetch_employee_schedule("2026-03-25", "2026-03-25", 2)

# Add a new appointment (employee_id/name must match config).
tech_name = "Ivan G."
crm.add_appointment(
    Appointment(
        type="estimate",
        reference_number="EST-9001",
        description="New lead estimate",
        scheduled_start=datetime(2026, 3, 25, 16, 0, tzinfo=TZ),
        scheduled_end=datetime(2026, 3, 25, 18, 0, tzinfo=TZ),
        employee_id=EMPLOYEE_NAME_TO_ID[tech_name],  # "5"
        employee_name=tech_name,
        zip_code="92704",
        city="Santa Ana",
    ),
    AppointmentExplanation(text="Closest to a same-day appointment in Irvine."),
)

# Export expected results to a .txt JSON file for comparison.
crm.export_schedule_file("2026-03-25", "2026-03-27", "expected_output.txt")
```

## Helper API

All methods are guarded by a single re-entrant lock, so concurrent use from
the helper functions preserves stored data and per-technician ordering.


| Method                                                          | Description                                                                                                                                                                                                    |
| --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `ingest_schedule_file(path) -> bool`                            | Load a technician-keyed schedule JSON as the CRM's entire state. Wipes existing data and resets to mirror the file exactly. Returns `True` on success, `False` for missing/malformed files (no partial state). |
| `get_all_schedules(start, end) -> dict[str, EmployeeSchedule]`  | Return all technician schedules whose appointments overlap the inclusive `[start, end]` window, keyed by censored technician name. Returns deep copies.                                                        |
| `fetch_employee_schedule(start, end, tech) -> EmployeeSchedule` | Return a single technician's schedule. `tech` may be a censored name (e.g. `"Alex K."`) or numeric id (`"2"` or `2`). Raises `TechnicianNotFoundError` if unresolved.                                          |
| `add_appointment(appointment, explanation) -> None`             | Add a new `Appointment` plus an `AppointmentExplanation` (or plain string). Visible in subsequent reads; inserted in earliest-to-latest order. Never edits the source file.                                    |
| `export_schedule_file(start, end, output_path) -> str`          | Write `get_all_schedules(start, end)` (explanations included) to a `.txt` JSON file. Returns the written path.                                                                                                 |


Dates may be passed as `YYYY-MM-DD` strings or `date`/`datetime` objects. The
window is inclusive and overlap-based, so multi-day jobs appear on every day
they touch.

## Schedule JSON format

A top-level object keyed by censored technician name, each value an
`EmployeeSchedule`. The top-level key, `employee_name`, and each appointment's
`employee_name` must all match; `employee_id` must be the id for that name in
`config.py`. Appointments are ordered earliest to latest.

```json
{
  "Ivan G.": {
    "employee_id": "5",
    "employee_name": "Ivan G.",
    "appointments": [
      {
        "type": "diagnostics",
        "reference_number": "INV-1001",
        "description": "AC system maintenance",
        "scheduled_start": "2026-03-25T08:00:00-07:00",
        "scheduled_end": "2026-03-25T10:00:00-07:00",
        "employee_id": "5",
        "employee_name": "Ivan G.",
        "customer_name": "Maria Lopez",
        "zip_code": "92704",
        "city": "Santa Ana",
        "explanation": null
      }
    ]
  }
}
```

- `explanation` is `null` for pre-existing (ingested) appointments. Appointments
added via `add_appointment` carry an explanation object:
`{ "text": "...", "author": null, "created_at": null }`.
- Datetimes are timezone-aware ISO 8601 in `America/Los_Angeles`.

The files in `data/` are sample starting states and incoming lead CSVs for the scheduler assignment.

## Technician roster

Defined in `simulated_crm/config.py`. Ids and censored names are fixed pairs:


| ID    | Censored name |
| ----- | ------------- |
| `"1"` | Andrew S.     |
| `"2"` | Alex K.       |
| `"3"` | Peter J.      |
| `"4"` | Jae Y.        |
| `"5"` | Ivan G.       |


Use `EMPLOYEE_NAME_TO_ID` and `EMPLOYEE_ID_TO_NAME` from `config.py` to resolve
between id and name in your scheduler code.

## Layout

```
simulated_crm/
  simulated_crm/
    __init__.py        # public exports
    models.py          # Appointment, AppointmentExplanation, EmployeeSchedule, EmployeeInfo
    config.py          # censored technician roster, timezone
    crm.py             # SimulatedCRM (mutex + helper methods)
    serialization.py   # JSON <-> models, tz-aware datetimes
  data/
    starting_schedule_1.json
    starting_schedule_2.json
    incoming_leads_1.csv
    incoming_leads_2.csv
  requirements.txt
  README.md
```