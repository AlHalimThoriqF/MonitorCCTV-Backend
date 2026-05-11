from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Type, TypeVar, Generic

from sqlalchemy.orm import Session
from pydantic import BaseModel

from core.config import Config
from constants.rooms import ROOM_LIST
from models.attendance_session import AttendanceSession
from models.camera import CctvCamera
from models.course import Course
from models.enrollment import Enrollment
from models.face_embedding import FaceEmbedding
from models.staff_academic_profile import StaffAcademicProfile
from models.student_profile import StudentProfile
from models.user import User
from models.enums import (
    AttendanceStatus,
    AttendanceSessionStatus,
    DayOfWeek,
    UserRole,
    Gender
)

# Import schemas
from schemas.user import UserBase, UserCreate
from schemas.course import CourseCreate
from schemas.camera import CameraCreate
from schemas.enrollment import EnrollmentCreate
from schemas.attendance import AttendanceSessionCreate

@dataclass(frozen=True)
class SeederResult:
    created: int = 0
    updated: int = 0

T = TypeVar("T", bound=BaseModel)

class DatabaseSeeder:
    def __init__(self) -> None:
        self.created = 0
        self.updated = 0
        self.registry: dict[str, Any] = {
            "users": {},
            "courses": {},
            "cameras": {},
            "sessions": {},
        }

    def run(self, session: Session) -> SeederResult:
        seed_methods = [
            self._seed_users,
            self._seed_courses,
            self._seed_enrollments,
            self._seed_sessions,
        ]
        for method in seed_methods:
            method(session)
        session.commit()
        return SeederResult(created=self.created, updated=self.updated)

    def _seed_users(self, session: Session) -> None:
        # User & Profile Specifications using Pydantic
        user_specs = [
            ("admin", UserBase(username=Config.ADMIN_NIP_NIM, full_name=Config.ADMIN_NAME, email=Config.ADMIN_EMAIL, phone=Config.ADMIN_PHONE, role=UserRole.admin, gender=Gender.male), None),
            ("lecturer", UserBase(username="D001", full_name="Dr. Rina Kartika", email="rina.kartika@monitorcctv.local", phone="081200000101", role=UserRole.academic_staff, gender=Gender.female), 
             (StaffAcademicProfile, {"nidn": "0421018501", "nis": "NIS-D001", "structural_title": "DOSEN"})),
            ("staff", UserBase(username="S001", full_name="Nadia Permata", email="nadia.permata@monitorcctv.local", phone="081200000201", role=UserRole.academic_staff, gender=Gender.female), 
             None),
            ("student_1", UserBase(username="2023001001", full_name="Aulia Putri", email="aulia.putri@student.monitorcctv.local", role=UserRole.student, gender=Gender.female), 
             (StudentProfile, {"nim": "2023001001", "study_program": "Teknik Informatika", "angkatan": 2023})),
            ("student_2", UserBase(username="2023001002", full_name="Rizky Saputra", email="rizky.saputra@student.monitorcctv.local", role=UserRole.student, gender=Gender.male), 
             (StudentProfile, {"nim": "2023001002", "study_program": "Teknik Informatika", "angkatan": 2023})),
        ]

        for key, user_schema, profile_data in user_specs:
            user = self._ensure_user(
                session,
                user_schema,
                password=Config.ADMIN_PASSWORD if key == "admin" else "usmjaya"
            )
            self.registry["users"][key] = user
            if profile_data:
                model, profile_values = profile_data
                profile_values["user_id"] = user.username
                self._ensure_entity_raw(session, model, {"user_id": user.username}, profile_values)

    def _seed_courses(self, session: Session) -> None:
        course_specs = [
            ("algoritma", CourseCreate(course_name="Algoritma dan Struktur Data", course_code="IF201", study_program="Teknik Informatika", sks=3, semester=2)),
            ("basis_data", CourseCreate(course_name="Basis Data", course_code="IF202", study_program="Teknik Informatika", sks=3, semester=2)),
        ]
        for key, schema in course_specs:
            self.registry["courses"][key] = self._ensure_entity(
                session, Course, {"course_code": schema.course_code}, schema
            )

    def _seed_enrollments(self, session: Session) -> None:
        course = self.registry["courses"]["algoritma"]
        lecturer = self.registry["users"]["lecturer"]
        
        schema = EnrollmentCreate(
            course_id=course.id,
            lecturer_id=lecturer.username,
            room="LAB-AI-01",
            class_type="A1",
            class_status="Teori",
            day_of_week=DayOfWeek.from_date(date.today()),
            start_time=time(8, 0),
            end_time=time(10, 30)
        )
        
        self._ensure_entity(
            session,
            Enrollment,
            {"lecturer_id": schema.lecturer_id, "course_id": schema.course_id, "day_of_week": schema.day_of_week},
            schema
        )

    def _seed_sessions(self, session: Session) -> None:
        today = date.today()
        enrollment = (
            session.query(Enrollment)
            .filter_by(
                lecturer_id=self.registry["users"]["lecturer"].username,
                course_id=self.registry["courses"]["algoritma"].id,
            )
            .first()
        )
        
        schema = AttendanceSessionCreate(
            enrollment_id=enrollment.id,
            date=today,
            start_time=enrollment.start_time,
            end_time=enrollment.end_time,
            status=AttendanceSessionStatus.OPEN
        )
        
        self.registry["sessions"]["today"] = self._ensure_entity(
            session, AttendanceSession, 
            {"enrollment_id": schema.enrollment_id, "date": schema.date},
            schema
        )

    def _ensure_user(self, session: Session, schema: UserBase, password: str = "usmjaya") -> User:
        values = schema.model_dump()
        user = session.query(User).filter_by(username=values["username"]).first()
        if user is None:
            user = User(**values)
            user.set_password(password)
            session.add(user)
            self.created += 1
        else:
            changed = self._assign_if_different(user, values)
            if not user.password_hash:
                user.set_password(password)
                changed = True
            if changed: self.updated += 1
        session.flush()
        return user

    def _ensure_entity(self, session: Session, model: type, lookup: dict[str, Any], schema: BaseModel):
        values = schema.model_dump()
        return self._ensure_entity_raw(session, model, lookup, values)

    def _ensure_entity_raw(self, session: Session, model: type, lookup: dict[str, Any], values: dict[str, Any]):
        item = session.query(model).filter_by(**lookup).first()
        if item is None:
            item = model(**values)
            session.add(item)
            self.created += 1
        elif self._assign_if_different(item, values):
            self.updated += 1
        session.flush()
        return item

    @staticmethod
    def _assign_if_different(item: Any, values: dict[str, Any]) -> bool:
        changed = False
        for field, value in values.items():
            if hasattr(item, field) and getattr(item, field) != value:
                setattr(item, field, value)
                changed = True
        return changed
