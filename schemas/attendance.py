from __future__ import annotations
import datetime
from pydantic import BaseModel, Field
from models.enums import AttendanceStatus, AttendanceSessionStatus

from schemas.academic import EnrollmentResponse

class AttendanceSessionBase(BaseModel):
    enrollment_id: str
    date: datetime.date
    meeting_number: int | None = None
    online_or_offline: str | None = None
    detail_room: str | None = None
    start_time: datetime.time
    end_time: datetime.time
    status: AttendanceSessionStatus = AttendanceSessionStatus.OPEN

class AttendanceSessionCreate(AttendanceSessionBase):
    pass

class AttendanceSessionResponse(AttendanceSessionBase):
    id: str
    created_at: datetime.datetime
    
    # Extended fields from properties
    course_id: str | None = None
    course_name: str | None = None
    course_code: str | None = None
    study_program: str | None = None
    lecturer_id: str | None = None
    lecturer_name: str | None = None
    day_of_week: str | None = None
    day_of_week_label: str | None = None
    room: str | None = None
    
    # Extra field for dashboard
    my_attendance: 'LecturerAttendanceResponse | None' = None
    
    # Nested
    enrollment: EnrollmentResponse | None = None

    class Config:
        from_attributes = True

class AttendanceSessionListWrapper(BaseModel):
    date: str | None = None
    attendance_sessions: list[AttendanceSessionResponse]
    count: int

class EnrollmentSessionListResponse(BaseModel):
    enrollment_id: str
    attendance_sessions: list[AttendanceSessionResponse]
    count: int

class AttendanceSessionListResponse(BaseModel):
    sessions: list[AttendanceSessionResponse]

class AttendanceSessionDetailResponse(BaseModel):
    message: str | None = None
    session: AttendanceSessionResponse

class LecturerAttendanceBase(BaseModel):
    session_id: str
    lecturer_id: str
    camera_id: str | None = None
    status: AttendanceStatus
    first_seen_at: datetime.datetime | None = None
    last_seen_at: datetime.datetime | None = None
    total_duration_seconds: int = 0
    snapshot_url: str | None = None
    confidence_score: float | None = None
    finalized: bool = False

class LecturerAttendanceResponse(LecturerAttendanceBase):
    id: str
    lecturer_name: str | None = None
    camera_name: str | None = None
    camera_location: str | None = None
    camera_area: str | None = None
    created_at: datetime.datetime
    updated_at: datetime.datetime

    class Config:
        from_attributes = True

class LecturerAttendanceListResponse(BaseModel):
    attendances: list[LecturerAttendanceResponse]

class LecturerAttendanceDetailResponse(BaseModel):
    lecturer_attendance: LecturerAttendanceResponse

class SessionAttendanceSummaryResponse(BaseModel):
    session: AttendanceSessionResponse
    is_monitoring_active: bool
    attendance_records: list[LecturerAttendanceResponse]
    status_counts: dict[str, int]

class SessionGenerationResponse(BaseModel):
    enrollment_id: str | None = None
    academic_period: str | None = None
    total_meetings: int | None = None
    created_count: int
    existing_count: int
    sessions: list[AttendanceSessionResponse]

    class Config:
        from_attributes = True

class AttendanceSessionSummary(BaseModel):
    id: str
    date: datetime.date | None = None
    meeting_number: int | None = None
    start_time: str | None = None
    end_time: str | None = None
    course_name: str | None = None
    lecturer_name: str | None = None
    room: str | None = None
    study_program: str | None = None
    logical_status: str
    attendance_status: str
    last_seen: str | None = None

class AttendanceSessionSummaryListResponse(BaseModel):
    sessions: list[AttendanceSessionSummary]
    count: int
