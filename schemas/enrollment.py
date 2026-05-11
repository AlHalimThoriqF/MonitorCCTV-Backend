from datetime import time
from pydantic import BaseModel
from models.enums import DayOfWeek

class EnrollmentBase(BaseModel):
    course_id: str
    lecturer_id: str
    room: str
    class_type: str
    class_status: str
    day_of_week: DayOfWeek

    period_id: str | None = None
    keterangan: str | None = None
    start_time: time
    end_time: time

class EnrollmentCreate(EnrollmentBase):
    pass

class EnrollmentResponse(EnrollmentBase):
    id: str

    class Config:
        from_attributes = True
