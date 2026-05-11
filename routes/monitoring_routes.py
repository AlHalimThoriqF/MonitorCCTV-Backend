from fastapi import APIRouter, Depends, Request, Query, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import desc, or_
from datetime import datetime
import pytz

from extensions import get_db
from models.user import User
from models.monitoring_log import MonitoringLog
from models.attendance_session import AttendanceSession
from models.enrollment import Enrollment
from models.course import Course
from models.lecturer_attendance import LecturerAttendance
from models.enums import UserRole, DayOfWeek
from routes.auth_routes import require_auth
from schemas.monitoring import (
    LecturerMonitoringListResponse, 
    UnifiedActivityLogListResponse,
    LecturerMonitoringInfo,
    MonitoringLogListResponse
)
from schemas.user import UserUpdateResponse
from pydantic import BaseModel
from typing import List, Dict
from routes.route_utils import require_internal_key

class ProfileUpdate(BaseModel):
    today_status: str | None = None
    contact: dict | None = None

class RecognitionPayload(BaseModel):
    camera_id: str
    user_id: str | None
    confidence_score: float
    bbox: List[int]
    frame: str # Base64
    detected_at: str

router = APIRouter(tags=["monitoring"])

WIB = pytz.timezone("Asia/Jakarta")

@router.get("/monitoring/all-logs", response_model=MonitoringLogListResponse)
def get_all_monitoring_logs(
    search: str | None = None,
    camera_id: str | None = None,
    start_date: str | None = None,
    end_date: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=200),
    _: object = Depends(require_auth(["admin"])),
    db: Session = Depends(get_db)
):
    query = db.query(MonitoringLog).options(joinedload(MonitoringLog.camera), joinedload(MonitoringLog.user))
    
    if search:
        # If we join User, we must ensure we don't duplicate results if search is empty
        query = query.join(MonitoringLog.user).filter(
            or_(
                User.full_name.ilike(f"%{search}%"),
                User.username.ilike(f"%{search}%"),
                MonitoringLog.user_id.ilike(f"%{search}%")
            )
        )
        
    if camera_id:
        query = query.filter(MonitoringLog.camera_id == camera_id)
        
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            query = query.filter(MonitoringLog.last_seen >= start_dt)
        except ValueError:
            pass
            
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(MonitoringLog.last_seen <= end_dt)
        except ValueError:
            pass
        
    total = query.count()
    logs = query.order_by(desc(MonitoringLog.last_seen)).offset((page - 1) * limit).limit(limit).all()
    
    return {
        "data": logs,
        "total": total,
        "page": page,
        "limit": limit
    }

@router.delete("/monitoring/logs/bulk-delete")
def bulk_delete_logs(
    days: int | None = Query(None, ge=1), 
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    all_data: bool = Query(False),
    _: object = Depends(require_auth(["admin"])),
    db: Session = Depends(get_db)
):
    """Menghapus log berdasarkan rentang waktu, jumlah hari, atau hapus semua."""
    query = db.query(MonitoringLog)
    
    if all_data:
        # No filter
        pass
    elif start_date and end_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(MonitoringLog.last_seen >= start_dt, MonitoringLog.last_seen <= end_dt)
        except ValueError:
            raise HTTPException(status_code=400, detail="Format tanggal tidak valid.")
    elif days:
        from datetime import timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)
        query = query.filter(MonitoringLog.last_seen < cutoff)
    else:
        raise HTTPException(status_code=400, detail="Tentukan kriteria penghapusan (rentang tanggal, hari, atau semua).")
        
    deleted_count = query.delete(synchronize_session=False)
    db.commit()
    return {"message": f"Berhasil menghapus {deleted_count} log.", "deleted_count": deleted_count}

@router.get("/monitoring/logs/export-csv")
def export_monitoring_logs_csv(
    start_date: str | None = Query(None),
    end_date: str | None = Query(None),
    _: object = Depends(require_auth(["admin"])),
    db: Session = Depends(get_db)
):
    import csv
    import io
    from fastapi.responses import StreamingResponse
    
    query = db.query(MonitoringLog).options(joinedload(MonitoringLog.camera), joinedload(MonitoringLog.user))
    
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            query = query.filter(MonitoringLog.last_seen >= start_dt)
        except ValueError:
            pass
            
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
            query = query.filter(MonitoringLog.last_seen <= end_dt)
        except ValueError:
            pass
        
    logs = query.order_by(desc(MonitoringLog.last_seen)).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["ID", "Username", "Nama User", "Kamera", "Lokasi", "Pertama Terlihat", "Terakhir Terlihat", "Durasi (Detik)", "Confidence"])
    
    for log in logs:
        writer.writerow([
            log.id,
            log.user_id,
            log.user.full_name if log.user else log.user_id,
            log.camera.camera_name if log.camera else "Unknown",
            log.camera.location if log.camera else "Unknown",
            log.first_seen.strftime("%Y-%m-%d %H:%M:%S"),
            log.last_seen.strftime("%Y-%m-%d %H:%M:%S"),
            log.duration_seconds,
            f"{log.similarity_score * 100:.1f}%"
        ])
        
    response_headers = {
        "Content-Disposition": f"attachment; filename=monitoring_logs_{start_date or 'all'}_to_{end_date or 'now'}.csv"
    }
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers=response_headers
    )

def _get_lecturer_status_info(user: User, db: Session):
    now = datetime.now(WIB).replace(tzinfo=None)
    today = now.date()
    current_time = now.time()
    
    # Latest Monitoring Log
    latest_log = (
        db.query(MonitoringLog)
        .filter(MonitoringLog.user_id == user.username)
        .order_by(desc(MonitoringLog.last_seen))
        .first()
    )
    
    # Current Active Session
    current_session = (
        db.query(AttendanceSession)
        .join(AttendanceSession.enrollment)
        .filter(
            AttendanceSession.date == today,
            Enrollment.lecturer_id == user.username,
            AttendanceSession.start_time <= current_time,
            AttendanceSession.end_time >= current_time
        )
        .first()
    )
    
    # Collect study programs from enrollments
    prodis = db.query(Course.study_program).join(Enrollment.course).filter(Enrollment.lecturer_id == user.username).distinct().all()
    prodi_list = [p[0] for p in prodis]

    # Collect schedules for today
    schedules = []
    enrollments = db.query(Enrollment).filter(
        Enrollment.lecturer_id == user.username
    ).all()
    
    for e in enrollments:
        schedules.append({
            "course_name": e.course_name,
            "hari": e.day_of_week_label,
            "jam": f"{e.start_time.strftime('%H:%M')} - {e.end_time.strftime('%H:%M')}",
            "ruang": e.room
        })

    return {
        "username": user.username,
        "full_name": user.full_name,
        "nidn": user.nidn,
        "nis": user.nis,
        "email": user.email,
        "phone": user.phone,
        "photo": user.photo,
        "study_programs": prodi_list,
        "structural_title": user.structural_title,
        "contact": user.contact,
        "today_status": user.today_status,
        "schedules": schedules, 
        "latest_attendance": {
            "camera_area": latest_log.camera_area if latest_log else None,
            "last_seen_at": latest_log.last_seen.isoformat() if latest_log else None,
            "snapshot_url": latest_log.snapshot_url if latest_log else None
        } if latest_log else None,
        "current_session": {
            "course_name": current_session.course_name,
            "room": current_session.room,
            "start_time": current_session.start_time.strftime("%H:%M"),
            "end_time": current_session.end_time.strftime("%H:%M")
        } if current_session else None
    }

@router.get("/monitoring/lecturers", response_model=LecturerMonitoringListResponse)
def get_lecturer_monitoring(
    search: str | None = None,
    study_program: str | None = None,
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    _: object = Depends(require_auth()), 
    db: Session = Depends(get_db)
):
    # 1. Base Query: Only Academic Staff
    query = db.query(User).filter(User.role == UserRole.academic_staff)
    
    # 2. Search Filter
    if search:
        query = query.filter(
            or_(
                User.full_name.ilike(f"%{search}%"),
                User.username.ilike(f"%{search}%")
            )
        )
        
    # 3. Study Program Filter (Join via Enrollment and Course)
    if study_program:
        query = query.join(User.teaching_enrollments).join(Enrollment.course).filter(
            Course.study_program == study_program
        )
        
    # 4. Pagination
    total = query.distinct().count()
    users = query.distinct().order_by(User.full_name.asc()).offset((page - 1) * limit).limit(limit).all()
    
    # 5. Build Result Data
    result_data = [_get_lecturer_status_info(u, db) for u in users]
        
    return {
        "data": result_data,
        "total": total,
        "page": page,
        "limit": limit
    }

@router.get("/monitoring/lecturers/{username}", response_model=LecturerMonitoringInfo)
def get_lecturer_detail(
    username: str,
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.username == username, User.role == UserRole.academic_staff).first()
    if not user:
        raise HTTPException(status_code=404, detail="Dosen tidak ditemukan")
    
    return _get_lecturer_status_info(user, db)

@router.get("/monitoring/lecturers/{username}/log", response_model=UnifiedActivityLogListResponse)
def get_lecturer_activity_log(
    username: str,
    limit: int = Query(20, ge=1, le=100),
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db)
):
    # Fetch latest monitoring logs for this user
    logs = (
        db.query(MonitoringLog)
        .filter(MonitoringLog.user_id == username)
        .order_by(desc(MonitoringLog.last_seen))
        .limit(limit)
        .all()
    )
    
    # Fetch latest attendance records for this user
    attendances = (
        db.query(LecturerAttendance)
        .filter(LecturerAttendance.lecturer_id == username)
        .order_by(desc(LecturerAttendance.created_at))
        .limit(limit)
        .all()
    )
    
    result = []
    
    # Process Monitoring Logs
    for log in logs:
        result.append({
            "id": log.id,
            "user_id": log.user_id,
            "user_name": log.user_name,
            "camera_id": log.camera_id,
            "camera_name": log.camera_name,
            "camera_area": log.camera_area,
            "first_seen_at": log.first_seen,
            "last_seen_at": log.last_seen,
            "total_duration_seconds": log.duration_seconds,
            "snapshot_url": log.snapshot_url,
            "confidence_score": log.similarity_score,
            "status": "Monitoring",
            "type": "monitoring",
            "created_at": log.last_seen
        })
        
    # Process Attendance Records
    for att in attendances:
        result.append({
            "id": att.id,
            "user_id": att.lecturer_id,
            "user_name": att.lecturer_name,
            "camera_id": att.camera_id,
            "camera_name": att.camera_name,
            "camera_area": att.camera_area,
            "first_seen_at": att.first_seen_at,
            "last_seen_at": att.last_seen_at,
            "total_duration_seconds": att.total_duration_seconds,
            "snapshot_url": att.snapshot_url,
            "confidence_score": att.confidence_score,
            "status": att.status.value,
            "type": "attendance",
            "created_at": att.created_at
        })
        
    # Sort by created_at desc
    result.sort(key=lambda x: x["created_at"] if x["created_at"] else datetime.min, reverse=True)
    
    return {"data": result[:limit]}

    
@router.put("/monitoring/my-profile", response_model=UserUpdateResponse)
async def update_lecturer_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(require_auth(["academic_staff"])),
    db: Session = Depends(get_db),
):
    """Dosen bisa mengupdate status harian dan info kontak mereka."""
    from models.user_contact import UserContact
    
    contact_record = db.query(UserContact).filter_by(user_id=current_user.username).first()
    if not contact_record:
        contact_record = UserContact(user_id=current_user.username)
        db.add(contact_record)
    
    if payload.today_status is not None:
        contact_record.today_status = payload.today_status
    if payload.contact is not None:
        contact_record.contact = payload.contact
    
    db.commit()
    # Return updated user to show new status/contact
    return {"message": "Profile berhasil diperbarui.", "user": current_user}


@router.get("/monitoring/cameras")
def get_all_cameras(
    db: Session = Depends(get_db),
    _: bool = Depends(require_internal_key)
):
    """Serve all cameras for the AI Worker without Auth."""
    from models.camera import CctvCamera
    return db.query(CctvCamera).all()

@router.get("/monitoring/embeddings")
def get_all_embeddings(
    db: Session = Depends(get_db),
    _: bool = Depends(require_internal_key)
):
    """Serve all face embeddings for the AI Worker."""
    from models.face_embedding import FaceEmbedding
    from models.user import User
    embeddings = (
        db.query(FaceEmbedding)
        .join(User, FaceEmbedding.user_id == User.username)
        .all()
    )
    
    result = {}
    for e in embeddings:
        if e.user_id not in result:
            result[e.user_id] = {
                "full_name": e.user.full_name if e.user else e.user_id,
                "embeddings": [],
            }
        result[e.user_id]["embeddings"].append(e.embedding_vector)
    
    return result

@router.post("/monitoring/recognition")
async def receive_recognition(
    payload: RecognitionPayload, 
    db: Session = Depends(get_db),
    _: bool = Depends(require_internal_key)
):
    """Receive recognition result from AI Worker."""
    from services.monitoring_log_service import process_external_detection
    
    # Process detection logic
    success = await process_external_detection(db, payload)
    
    if not success:
        raise HTTPException(status_code=500, detail="Failed to process recognition result")
        
    return {"status": "success"}
