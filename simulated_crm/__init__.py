"""
simulated_crm: a file-backed, thread-safe stand-in for a live CRM.

Public API:
    SimulatedCRM          -- the CRM with all helper methods
    Appointment           -- normalized appointment model
    AppointmentExplanation-- justification attached to added appointments
    EmployeeSchedule      -- a technician's sorted appointment list
    EmployeeInfo          -- lightweight technician reference
    TechnicianNotFoundError
"""

from .crm import SimulatedCRM, TechnicianNotFoundError
from .models import (
    Appointment,
    AppointmentExplanation,
    EmployeeInfo,
    EmployeeSchedule,
)

__all__ = [
    "SimulatedCRM",
    "TechnicianNotFoundError",
    "Appointment",
    "AppointmentExplanation",
    "EmployeeInfo",
    "EmployeeSchedule",
]
