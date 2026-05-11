from __future__ import annotations

import enum
from datetime import date as date_type


class UserRole(enum.Enum):
    student = "student"
    academic_staff = "academic_staff"
    admin= "admin"


class Gender(enum.Enum):
    male = "male"
    female = "female"


class DayOfWeek(enum.Enum):
    MONDAY = "MONDAY"
    TUESDAY = "TUESDAY"
    WEDNESDAY = "WEDNESDAY"
    THURSDAY = "THURSDAY"
    FRIDAY = "FRIDAY"

    @classmethod
    def from_date(cls, value: date_type) -> "DayOfWeek":
        ordered = [
            cls.MONDAY,
            cls.TUESDAY,
            cls.WEDNESDAY,
            cls.THURSDAY,
            cls.FRIDAY,
        ]
        try:
            return ordered[value.weekday()]
        except IndexError:
            # Weekend fallback
            return cls.MONDAY

    @classmethod
    def coerce(cls, value: str | "DayOfWeek") -> "DayOfWeek":
        if isinstance(value, cls):
            return value

        normalized = str(value).strip().upper()
        aliases = {
            "SENIN": cls.MONDAY.value,
            "SELASA": cls.TUESDAY.value,
            "RABU": cls.WEDNESDAY.value,
            "KAMIS": cls.THURSDAY.value,
            "JUMAT": cls.FRIDAY.value,
            "JUM'AT": cls.FRIDAY.value,
        }
        return cls(aliases.get(normalized, normalized))

    @property
    def label(self) -> str:
        labels = {
            self.MONDAY: "Senin",
            self.TUESDAY: "Selasa",
            self.WEDNESDAY: "Rabu",
            self.THURSDAY: "Kamis",
            self.FRIDAY: "Jumat",
        }
        return labels[self]


class ClassStatus(enum.Enum):
    pagi = "pagi"
    sore = "sore"


class AttendanceStatus(enum.Enum):
    hadir = "hadir"
    terlambat = "terlambat"
    tidak_hadir = "tidak_hadir"


class AttendanceSessionStatus(enum.Enum):
    OPEN = "OPEN"
    CLOSED = "CLOSED"



# Removed CameraStatus as requested


CAMERA_COVERAGES = [
    "indoor",
    "outdoor",
]
