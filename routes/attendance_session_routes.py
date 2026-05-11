from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from extensions import get_db
from routes.auth_routes import require_auth
from routes.route_utils import _parse_date
from services.attendance_session_service import generate_attendance_sessions, get_sessions_for_date, now_wib
from schemas.attendance import (
    AttendanceSessionListWrapper, EnrollmentSessionListResponse,
    AttendanceSessionResponse, AttendanceSessionListResponse,
    SessionGenerationResponse, AttendanceSessionSummaryListResponse
)
from models.lecturer_attendance import LecturerAttendance

router = APIRouter(prefix="/attendance-sessions", tags=["attendance-sessions"])


class GenerateAttendanceSessionsPayload(BaseModel):
    date: str | None = None


@router.get("/today", response_model=AttendanceSessionListWrapper)
def get_today_attendance_sessions(
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    today = now_wib().date().isoformat()
    target_date = _parse_date(today, "date")
    sessions = get_sessions_for_date(db, target_date)
    return {
        "date": target_date.isoformat(),
        "attendance_sessions": sessions,
        "count": len(sessions),
    }


@router.get("/today/summary", response_model=AttendanceSessionSummaryListResponse)
def get_today_sessions_summary_endpoint(
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    from services.attendance_session_service import get_today_sessions_summary
    data = get_today_sessions_summary(db)
    return {"sessions": data, "count": len(data)}


@router.post("/generate", response_model=SessionGenerationResponse)
def generate_today_attendance_sessions(
    payload: GenerateAttendanceSessionsPayload | None = None,
    _: object = Depends(require_auth(["admin"])),
    db: Session = Depends(get_db),
):
    target_date = None
    if payload and payload.date:
        target_date = _parse_date(payload.date, "date")

    try:
        return generate_attendance_sessions(db, target_date=target_date)
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Gagal generate attendance session: {error}") from error


@router.get("/{enrollment_id}", response_model=EnrollmentSessionListResponse)
def get_attendance_sessions_by_enrollment(
    enrollment_id: str,
    db: Session = Depends(get_db),
    _: object = Depends(require_auth()),
):
    from services.attendance_session_service import get_sessions_by_enrollment
    from models.lecturer_attendance import LecturerAttendance

    sessions = get_sessions_by_enrollment(db, enrollment_id)
    
    for item in sessions:
        # Ambil kehadiran dosen untuk sesi ini
        lect_id = item.lecturer_id
        att = db.query(LecturerAttendance).filter_by(session_id=item.id, lecturer_id=lect_id).first()
        item.my_attendance = att
        
    return {
        "enrollment_id": enrollment_id,
        "attendance_sessions": sessions,
        "count": len(sessions),
    }


@router.post("/{enrollment_id}/regenerate", response_model=SessionGenerationResponse)
def regenerate_enrollment_sessions(
    enrollment_id: str,
    db: Session = Depends(get_db),
    _: object = Depends(require_auth(["admin"])),
):
    from services.attendance_session_service import regenerate_sessions_for_enrollment

    try:
        return regenerate_sessions_for_enrollment(db, enrollment_id)
    except HTTPException:
        raise
    except Exception as error:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Gagal regenerate sessions: {error}") from error
