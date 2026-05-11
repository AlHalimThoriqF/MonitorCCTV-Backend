import os
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from sqlalchemy.orm import Session

from extensions import get_db
from models import AttendanceSession, CctvCamera
from models.lecturer_attendance import LecturerAttendance
from models.enums import AttendanceSessionStatus, AttendanceStatus
from routes.auth_routes import require_auth
# AI logic moved to external AI Worker
from services.attendance_session_service import now_wib, refresh_session_statuses
from schemas.attendance import (
    LecturerAttendanceResponse, LecturerAttendanceListResponse, LecturerAttendanceDetailResponse,
    SessionAttendanceSummaryResponse, AttendanceSessionResponse, AttendanceSessionDetailResponse,
    AttendanceSessionListWrapper
)
from schemas.academic import EnrollmentListResponse, CourseResponse, LecturerEnrollmentsResponse
from schemas.monitoring import LecturerMonitoringListResponse, LecturerMonitoringInfo, UnifiedActivityLogListResponse, MyMonitoringHistoryResponse

router = APIRouter(prefix="/lecturer-attendance", tags=["lecturer-attendance"])


# ── Internal Helpers ────────────────────────────────────────────────────────

def _is_owner_or_admin(user, session):
    if user.role.value == "admin":
        return True
    return session.lecturer_id == user.username


# ── List semua records ──────────────────────────────────────────────────────

@router.get("", response_model=LecturerAttendanceListResponse)
def get_all_lecturer_attendance(
    session_id: str = None,
    lecturer_id: str = None,
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    """
    Ambil semua record LecturerAttendance.
    Bisa difilter dengan query param: ?session_id=... atau ?lecturer_id=...
    """
    query = db.query(LecturerAttendance)
    if session_id:
        query = query.filter(LecturerAttendance.session_id == session_id)
    if lecturer_id:
        query = query.filter(LecturerAttendance.lecturer_id == lecturer_id)

    records = query.order_by(LecturerAttendance.created_at.desc()).all()
    return {"attendances": records}


# ── Detail satu record ──────────────────────────────────────────────────────


# ── Monitoring Control ──────────────────────────────────────────────────────

@router.post("/sessions/{session_id}/start")
def start_session_monitoring(
    session_id: str,
    current_user: object = Depends(require_auth(["admin", "academic_staff"])),
    db: Session = Depends(get_db),
):
    """Mulai monitoring kamera untuk sesi ini."""
    session = db.query(AttendanceSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")

    if not _is_owner_or_admin(current_user, session):
        raise HTTPException(status_code=403, detail="Anda tidak memiliki izin untuk memulai sesi ini.")

    refresh_session_statuses(db, [session])

    now = now_wib()
    if session.status == AttendanceSessionStatus.CLOSED or (session.end_at and now > session.end_at):
        raise HTTPException(status_code=400, detail="Sesi sudah berakhir, monitoring tidak bisa dimulai.")

    # Status OPEN means the backend will match incoming detections from AI Worker to this session
    session.status = AttendanceSessionStatus.OPEN
    db.commit()

    return {
        "message": "Monitoring berhasil dimulai (Passive Mode).",
        "session_id": session_id,
        "lecturer_id": session.lecturer_id,
    }


@router.post("/sessions/{session_id}/stop")
def stop_session_monitoring(
    session_id: str,
    current_user: object = Depends(require_auth(["admin", "academic_staff"])),
    db: Session = Depends(get_db),
):
    """Hentikan monitoring kamera untuk sesi ini."""
    session = db.query(AttendanceSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")

    if not _is_owner_or_admin(current_user, session):
        raise HTTPException(status_code=403, detail="Anda tidak memiliki izin untuk menghentikan sesi ini.")

    session.status = AttendanceSessionStatus.CLOSED
    db.commit()
    return {"message": "Monitoring berhasil dihentikan.", "session_id": session_id}


@router.get("/active/sessions")
def get_active_sessions(
    db: Session = Depends(get_db),
    _: object = Depends(require_auth()),
):
    """Daftar session_id yang sedang terbuka statusnya."""
    from models.enums import AttendanceSessionStatus
    active = db.query(AttendanceSession.id).filter(AttendanceSession.status == AttendanceSessionStatus.OPEN).all()
    active_ids = [a[0] for a in active]
    return {"active_sessions": active_ids, "count": len(active_ids)}


@router.put("/sessions/{session_id}/status", response_model=AttendanceSessionDetailResponse)
async def update_session_status(
    session_id: str,
    request: Request,
    current_user: object = Depends(require_auth(["admin", "academic_staff"])),
    db: Session = Depends(get_db),
):
    """Update status online/offline dan materi untuk sesi ini."""
    session = db.query(AttendanceSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")

    if not _is_owner_or_admin(current_user, session):
        raise HTTPException(status_code=403, detail="Anda tidak memiliki izin untuk memperbarui sesi ini.")

    data = await request.json()
    if "online_or_offline" in data:
        session.online_or_offline = data["online_or_offline"]
    if "detail_room" in data:
        session.detail_room = data["detail_room"]
    
    db.commit()
    return {"message": "Status sesi berhasil diperbarui.", "session": session}


@router.get("/sessions/{session_id}/summary", response_model=SessionAttendanceSummaryResponse)
def get_session_attendance_summary(
    session_id: str,
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    """
    Ringkasan attendance untuk satu sesi:
    - Data sesi
    - Daftar record attendance dosen
    - Status monitoring (active/inactive)
    """
    session = db.query(AttendanceSession).filter_by(id=session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Sesi tidak ditemukan.")

    records = (
        db.query(LecturerAttendance)
        .filter_by(session_id=session_id)
        .all()
    )

    status_counts = {
        "hadir": 0,
        "terlambat": 0,
        "tidak_hadir": 0,
    }
    for r in records:
        if r.status:
            status_counts[r.status.value] = status_counts.get(r.status.value, 0) + 1

    return {
        "session": session,
        "is_monitoring_active": session.status == AttendanceSessionStatus.OPEN,
        "attendance_records": records,
        "status_counts": status_counts,
    }


# ── Lecturer Dashboard Endpoints ───────────────────────────────────────────

@router.get("/my-schedule", response_model=EnrollmentListResponse)
def get_my_schedule(
    current_user: object = Depends(require_auth(["academic_staff"])),
    db: Session = Depends(get_db),
):
    """Ambil jadwal mengajar untuk dosen yang sedang login."""
    from models.enrollment import Enrollment
    items = db.query(Enrollment).filter_by(lecturer_id=current_user.username).all()
    return {"enrollments": items}


@router.get("/schedules/{username}", response_model=LecturerEnrollmentsResponse)
def get_lecturer_enrollments(
    username: str,
    db: Session = Depends(get_db),
    _: object = Depends(require_auth()),
):
    """Ambil daftar mata kuliah (enrollments) untuk dosen tertentu."""
    from models.user import User
    from models.enrollment import Enrollment
    
    lecturer = db.query(User).filter_by(username=username).first()
    if not lecturer:
        raise HTTPException(status_code=404, detail="Dosen tidak ditemukan.")
        
    enrollments = (
        db.query(Enrollment)
        .filter_by(lecturer_id=username)
        .order_by(Enrollment.day_of_week.asc(), Enrollment.start_time.asc())
        .all()
    )
    return {
        "lecturer": lecturer,
        "enrollments": enrollments
    }


@router.get("/my-attendance-history", response_model=LecturerAttendanceListResponse)
def get_my_attendance_history(
    current_user: object = Depends(require_auth(["academic_staff"])),
    db: Session = Depends(get_db),
):
    """Ambil riwayat kehadiran untuk dosen yang sedang login."""
    records = (
        db.query(LecturerAttendance)
        .filter_by(lecturer_id=current_user.username)
        .order_by(LecturerAttendance.created_at.desc())
        .all()
    )
    return {"attendances": records}
    

@router.get("/my-monitoring-history")
def get_my_monitoring_history(
    current_user: object = Depends(require_auth(["academic_staff"])),
    db: Session = Depends(get_db),
):
    """Ambil riwayat monitoring (luar sesi) untuk dosen yang sedang login."""
    from models.monitoring_log import MonitoringLog
    from models.camera import CctvCamera
    
    # Manual join to be absolutely sure data is retrieved
    query_results = (
        db.query(MonitoringLog, CctvCamera)
        .join(CctvCamera, MonitoringLog.camera_id == CctvCamera.id)
        .filter(MonitoringLog.user_id == current_user.username)
        .order_by(MonitoringLog.last_seen.desc())
        .all()
    )
    
    monitoring_records = []
    for monitoring, camera in query_results:
        # Aggressive fallback to ensure something shows up
        display_name = camera.camera_name or f"Cam-{monitoring.camera_id[:8]}"
        display_location = camera.location or "No Location"
        
        monitoring_records.append({
            "id": monitoring.id,
            "camera_id": monitoring.camera_id,
            "camera_name": display_name,
            "location": display_location,
            "rtsp_url": camera.rtsp_url,
            "camera_status": camera.status.value if hasattr(camera.status, 'value') else camera.status,
            "first_seen": monitoring.first_seen.isoformat() if monitoring.first_seen else None,
            "last_seen": monitoring.last_seen.isoformat() if monitoring.last_seen else None,
            "duration_seconds": monitoring.duration_seconds,
            "similarity_score": monitoring.similarity_score,
            "snapshot_url": monitoring.snapshot_url
        })
    
    return {"monitoring_records": monitoring_records}


@router.get("/my-sessions/today", response_model=AttendanceSessionListWrapper)
def get_my_sessions_today(
    current_user: object = Depends(require_auth(["academic_staff"])),
    db: Session = Depends(get_db),
):
    """Ambil sesi mengajar hari ini untuk dosen yang sedang login."""
    from services.attendance_session_service import get_today_sessions, generate_attendance_sessions
    from models.lecturer_attendance import LecturerAttendance

    # Pastikan sesi hari ini sudah digenerate
    generate_attendance_sessions(db)
    
    all_today = get_today_sessions(db)
    # Filter only sessions belonging to this lecturer
    sessions = [s for s in all_today if s.lecturer_id == current_user.username]
    
    for item in sessions:
        # Ambil kehadiran dosen untuk sesi ini
        lect_id = item.lecturer_id
        att = db.query(LecturerAttendance).filter_by(session_id=item.id, lecturer_id=lect_id).first()
        item.my_attendance = att
        
    return {
        "enrollment_id": None,
        "attendance_sessions": sessions,
        "count": len(sessions),
    }


# ── Detail satu record (Diletakkan terakhir agar tidak menimpa route lain) ───

@router.get("/{record_id}", response_model=LecturerAttendanceDetailResponse)
def get_lecturer_attendance_detail(
    record_id: str,
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    record = db.query(LecturerAttendance).filter_by(id=record_id).first()
    if not record:
        raise HTTPException(status_code=404, detail="Record tidak ditemukan.")
    return {"lecturer_attendance": record}


# ── Monitoring Dosen (User Dashboard) ───────────────────────────────────────

@router.get("/monitoring/lecturers", response_model=LecturerMonitoringListResponse)
def get_lecturer_monitoring(
    search: str = None,
    study_program: str = None,
    page: int = 1,
    limit: int = 12,
    current_user: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    from sqlalchemy import or_, and_, exists
    from models.user import User
    from models.enums import UserRole
    from models.enrollment import Enrollment
    from models.course import Course
    from models.monitoring_log import MonitoringLog
    from models.camera import CctvCamera
    from models.staff_academic_profile import StaffAcademicProfile
    from models.student_profile import StudentProfile

    # Base query: only academic staff
    query = db.query(User).filter(User.role == UserRole.academic_staff)
    
    # Filter by search if provided
    if search:
        query = query.filter(
            (User.full_name.ilike(f"%{search}%")) | (User.username.ilike(f"%{search}%"))
        )

    # ── Role-Based Filtering Logic ───────────────────────────────────────────
    
    HIGH_POSITIONS = ["DEKAN", "WAKIL_DEKAN"]
    
    if current_user.role.value in ["admin", "academic_staff"]:
        # Admin and Lecturers can see everyone, but filter by prodi if requested
        if study_program:
            query = query.filter(
                User.teaching_enrollments.any(
                    Enrollment.course.has(Course.study_program == study_program)
                )
            )
    elif current_user.role.value == "student":
        # Students see lecturers who teach in their prodi OR have high positions
        student_prodi = db.query(StudentProfile.study_program).filter_by(user_id=current_user.username).scalar()
        
        if student_prodi:
            query = query.filter(
                or_(
                    User.staff_academic_profile.has(StaffAcademicProfile.structural_title.in_(HIGH_POSITIONS)),
                    User.teaching_enrollments.any(
                        Enrollment.course.has(Course.study_program == student_prodi)
                    )
                )
            )
        else:
            # Fallback to only high positions
            query = query.filter(User.staff_academic_profile.has(StaffAcademicProfile.structural_title.in_(HIGH_POSITIONS)))

    # Apply pagination
    total = query.distinct().count()
    lecturers = query.distinct().order_by(User.full_name.asc()).offset((page - 1) * limit).limit(limit).all()
    
    results = []
    for lect in lecturers:
        # Get current active session
        from services.attendance_session_service import now_wib
        today = now_wib().date()
        current_session = (
            db.query(AttendanceSession)
            .join(Enrollment, AttendanceSession.enrollment_id == Enrollment.id)
            .filter(
                Enrollment.lecturer_id == lect.username,
                AttendanceSession.date == today,
                AttendanceSession.status == AttendanceSessionStatus.OPEN
            )
            .order_by(AttendanceSession.start_time.desc())
            .first()
        )
        
        latest_attendance = (
            db.query(LecturerAttendance)
            .filter_by(lecturer_id=lect.username)
            .order_by(LecturerAttendance.created_at.desc())
            .first()
        )
        
        latest_monitoring = (
            db.query(MonitoringLog)
            .filter_by(user_id=lect.username)
            .order_by(MonitoringLog.last_seen.desc())
            .first()
        )
        
        status_data = None
        if latest_attendance and latest_monitoring:
            if latest_attendance.last_seen_at and latest_monitoring.last_seen:
                if latest_attendance.last_seen_at >= latest_monitoring.last_seen:
                    status_data = latest_attendance
                else:
                    status_data = latest_monitoring
            elif latest_attendance.last_seen_at:
                status_data = latest_attendance
            else:
                status_data = latest_monitoring
        elif latest_attendance:
            status_data = latest_attendance
        elif latest_monitoring:
            status_data = latest_monitoring
        
        # Get taught prodis for display
        lect_prodis = (
            db.query(Course.study_program)
            .join(Enrollment, Course.id == Enrollment.course_id)
            .filter(Enrollment.lecturer_id == lect.username)
            .distinct()
            .all()
        )
        display_prodis = [p[0] for p in lect_prodis if p[0]]

        # Get schedules (enrollments)
        enrollments = db.query(Enrollment).filter_by(lecturer_id=lect.username).all()
        schedules = [
            {
                "day_of_week": e.day_of_week.value if e.day_of_week else None,
                "day_of_week_label": e.day_of_week_label,
                "start_time": e.start_time.strftime("%H:%M") if e.start_time else None,
                "end_time": e.end_time.strftime("%H:%M") if e.end_time else None,
                "hari": e.day_of_week_label,
                "jam": (
                    f"{e.start_time.strftime('%H:%M')} - {e.end_time.strftime('%H:%M')}"
                    if e.start_time and e.end_time
                    else None
                ),
                "ruang": e.room,
                "course_name": e.course.course_name if e.course else None,
            }
            for e in enrollments
        ]

        # Convert current_session to dict and include properties
        session_dict = None
        if current_session:
            # We use AttendanceSessionResponse to ensure properties like course_name and room are included
            from schemas.attendance import AttendanceSessionResponse
            session_dict = jsonable_encoder(AttendanceSessionResponse.from_orm(current_session))

        results.append({
            "username": lect.username,
            "full_name": lect.full_name,
            "nidn": lect.staff_academic_profile.nidn if lect.staff_academic_profile else None,
            "nis": lect.staff_academic_profile.nis if lect.staff_academic_profile else None,
            "email": lect.email if lect.email else "-",
            "phone": lect.phone if lect.phone else "-",
            "photo": lect.photo,
            "study_programs": display_prodis,
            "structural_title": lect.staff_academic_profile.structural_title if lect.staff_academic_profile else "Dosen",
            "contact": lect.user_contact.contact if lect.user_contact else {},
            "today_status": lect.user_contact.today_status if lect.user_contact else None,
            "schedules": schedules,
            "latest_attendance": jsonable_encoder(status_data) if status_data else None,
            "current_session": session_dict,
        })
        
    return {
        "data": results,
        "total": total,
        "page": page,
        "limit": limit
    }


@router.get("/monitoring/lecturers/{username}/log", response_model=UnifiedActivityLogListResponse)
def get_lecturer_activity_log(
    username: str,
    limit: int = 20,
    _: object = Depends(require_auth()),
    db: Session = Depends(get_db),
):
    from models.monitoring_log import MonitoringLog
    from models.camera import CctvCamera

    # Fetch attendance records
    attendance_records = (
        db.query(LecturerAttendance)
        .filter_by(lecturer_id=username)
        .order_by(LecturerAttendance.created_at.desc())
        .limit(limit)
        .all()
    )
    
    # Fetch monitoring records
    monitoring_records = (
        db.query(MonitoringLog)
        .filter_by(user_id=username)
        .order_by(MonitoringLog.last_seen.desc())
        .limit(limit)
        .all()
    )
    
    # Merge and unify logs
    logs = []
    for r in attendance_records:
        r.type = "attendance"
        logs.append(r)
        
    for r in monitoring_records:
        r.type = "monitoring"
        r.status = "hadir"
        # Snapshot path adjustment if needed, but schema can handle it
        logs.append(r)
        
    # Sort by time, handling None values
    logs.sort(key=lambda x: x.last_seen_at or datetime.min, reverse=True)
    
    return {"data": logs[:limit]}
