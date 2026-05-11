from datetime import datetime
from pydantic import BaseModel

# Removed CameraStatus import

class CameraBase(BaseModel):
    camera_name: str
    location: str
    rtsp_url: str
    coverage_type: str | None = "indoor"


class CameraResponse(CameraBase):
    id: str

    class Config:
        from_attributes = True

class CameraListResponse(BaseModel):
    cameras: list[CameraResponse]

class CameraDetailResponse(BaseModel):
    message: str | None = None
    camera: CameraResponse

class LecturerMonitoringEventResponse(BaseModel):
    id: str
    user_id: str
    user_name: str | None = None
    camera_id: str | None = None
    camera_name: str | None = None
    camera_location: str | None = None
    camera_area: str | None = None
    camera: CameraResponse | None = None
    first_seen: datetime
    last_seen: datetime
    duration_seconds: int
    similarity_score: float
    snapshot_url: str | None = None

    class Config:
        from_attributes = True

class LecturerMonitoringEventListResponse(BaseModel):
    data: list[LecturerMonitoringEventResponse]

class MonitoringLogListResponse(BaseModel):
    data: list[LecturerMonitoringEventResponse]
    total: int
    page: int
    limit: int

class MyMonitoringHistoryResponse(BaseModel):
    monitoring_records: list[LecturerMonitoringEventResponse]

class MonitoringSummary(BaseModel):
    total_users: int
    present_today: int
    late_today: int
    absent_today: int

class LecturerMonitoringInfo(BaseModel):
    username: str
    full_name: str
    nidn: str | None = None
    nis: str | None = None
    email: str | None = None
    phone: str | None = None
    photo: str | None = None
    study_programs: list[str]
    structural_title: str | None = None
    contact: dict | None = None
    today_status: str | None = None
    schedules: list[dict]
    latest_attendance: dict | None = None
    current_session: dict | None = None

class LecturerMonitoringListResponse(BaseModel):
    data: list[LecturerMonitoringInfo]
    total: int
    page: int
    limit: int

class UnifiedActivityLog(BaseModel):
    id: str
    user_id: str
    user_name: str | None = None
    camera_id: str | None = None
    camera_name: str | None = None
    camera_area: str | None = None
    first_seen_at: datetime | None = None
    last_seen_at: datetime | None = None
    total_duration_seconds: int = 0
    snapshot_url: str | None = None
    confidence_score: float | None = None
    status: str | None = None
    type: str # 'attendance' or 'monitoring'
    created_at: datetime | None = None

    class Config:
        from_attributes = True

class UnifiedActivityLogListResponse(BaseModel):
    data: list[UnifiedActivityLog]
