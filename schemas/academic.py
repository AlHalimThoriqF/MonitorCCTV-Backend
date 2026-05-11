from __future__ import annotations
import datetime
from pydantic import BaseModel
from models.enums import DayOfWeek
from schemas.user import UserResponse

class AcademicPeriodBase(BaseModel):
    name: str
    start_date: datetime.date
    end_date: datetime.date
    is_active: bool = False

class AcademicPeriodResponse(AcademicPeriodBase):
    id: str

    class Config:
        from_attributes = True

class CourseBase(BaseModel):
    course_name: str
    course_code: str
    study_program: str
    sks: int
    semester: int | None = None

class CourseResponse(CourseBase):
    id: str

    class Config:
        from_attributes = True

class CourseListResponse(BaseModel):
    courses: list[CourseResponse]

class EnrollmentBase(BaseModel):
    course_id: str
    lecturer_id: str
    room: str
    class_type: str
    class_status: str
    day_of_week: DayOfWeek

    period_id: str | None = None
    keterangan: str | None = None
    start_time: datetime.time
    end_time: datetime.time

class EnrollmentResponse(EnrollmentBase):
    id: str
    course_name: str | None = None
    course_code: str | None = None
    lecturer_name: str | None = None
    day_of_week_label: str | None = None
    
    # Nested
    lecturer: UserResponse | None = None
    course: CourseResponse | None = None

    class Config:
        from_attributes = True

class AcademicListResponse(BaseModel):
    items: list[CourseResponse] | list[EnrollmentResponse] | list[AcademicPeriodResponse]

class EnrollmentListResponse(BaseModel):
    enrollments: list[EnrollmentResponse]

class CourseDetailResponse(BaseModel):
    message: str | None = None
    course: CourseResponse

class EnrollmentDetailResponse(BaseModel):
    message: str | None = None
    enrollment: EnrollmentResponse

class AcademicPeriodDetailResponse(BaseModel):
    message: str | None = None
    academic_period: AcademicPeriodResponse

class AcademicPeriodListResponse(BaseModel):
    academic_periods: list[AcademicPeriodResponse]

class EnrollmentOptionsResponse(BaseModel):
    room_list: list[str]
    day_list: list[str]
    day_options: list[dict]
    status_kelas_list: list[str]
    lecturers: list[dict]
    courses: list[CourseResponse]
    academic_periods: list[AcademicPeriodResponse]

class LecturerEnrollmentsResponse(BaseModel):
    lecturer: UserResponse
    enrollments: list[EnrollmentResponse]
