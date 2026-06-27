"""
Domain models for the simulated CRM.

``Appointment`` omits ``source_account`` (not relevant to the assignment) and
includes an optional ``explanation`` that records *why* an appointment was
scheduled. Pre-existing (ingested) appointments have ``explanation = None``;
appointments added through the CRM carry one.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AppointmentExplanation(BaseModel):
    """A human-readable justification for an appointment placement.

    Attached to an appointment when it is added to the CRM and preserved in
    schedule exports so expected results can be compared against an
    applicant's solution.
    """

    text: str
    author: str | None = None
    created_at: datetime | None = None


class Appointment(BaseModel):
    """A normalized appointment for a single technician."""

    type: str  # "estimate", "diagnostics", "warranty", or "tune up"
    reference_number: str  # invoice_number or estimate_number
    description: str = ""
    scheduled_start: datetime
    scheduled_end: datetime
    employee_id: str
    employee_name: str  # Canonical name
    customer_name: str | None = None
    zip_code: str | None = None
    city: str | None = None
    explanation: AppointmentExplanation | None = None


class EmployeeSchedule(BaseModel):
    """A technician's full schedule: a sorted list of appointments."""

    employee_id: str
    employee_name: str
    appointments: list[Appointment] = Field(default_factory=list)


class EmployeeInfo(BaseModel):
    """Lightweight technician reference."""

    id: str
    name: str
