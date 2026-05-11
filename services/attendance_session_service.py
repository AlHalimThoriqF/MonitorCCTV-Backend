from __future__ import annotations

from datetime import date as date_type, datetime

import pytz
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models.attendance_session import AttendanceSession
from models.enrollment import Enrollment
from models.enums import AttendanceSessionStatus, DayOfWeek

WIB = pytz.timezone("Asia/Jakarta")


def now_wib() -> datetime:
    return datetime.now(WIB).replace(tzinfo=None)


def resolve_session_status(session_date, end_time, current_time: datetime | None = None) -> AttendanceSessionStatus:
    current_time = current_time or now_wib()
    end_at = datetime.combine(session_date, end_time)
    if end_at < current_time:
        return AttendanceSessionStatus.CLOSED
    return AttendanceSessionStatus.OPEN


def refresh_session_statuses(
    db: Session,
    sessions: list[AttendanceSession] | None = None,
    *,
    current_time: datetime | None = None,
) -> list[AttendanceSession]:
    current_time = current_time or now_wib()
    target_sessions = sessions if sessions is not None else db.query(AttendanceSession).all()
    has_updates = False

    for item in target_sessions:
        next_status = resolve_session_status(item.date, item.end_time, current_time)
        if item.status != next_status:
            item.status = next_status
            has_updates = True

    if has_updates:
        db.commit()
        for item in target_sessions:
            db.refresh(item)

    return target_sessions


def get_sessions_for_date(db: Session, target_date: date_type) -> list[AttendanceSession]:
    sessions = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.date == target_date)
        .order_by(AttendanceSession.start_time.asc(), AttendanceSession.created_at.asc())
        .all()
    )
    return refresh_session_statuses(db, sessions)


def get_today_sessions(db: Session) -> list[AttendanceSession]:
    return get_sessions_for_date(db, now_wib().date())


def get_sessions_by_enrollment(db: Session, enrollment_id: str) -> list[AttendanceSession]:
    from sqlalchemy.orm import joinedload
    sessions = (
        db.query(AttendanceSession)
        .options(
            joinedload(AttendanceSession.enrollment).joinedload(Enrollment.course)
        )
        .filter(AttendanceSession.enrollment_id == enrollment_id)
        .order_by(AttendanceSession.meeting_number.asc(), AttendanceSession.date.asc())
        .all()
    )
    return refresh_session_statuses(db, sessions)


def delete_sessions_for_enrollment(db: Session, enrollment_id: str) -> int:
    """
    Menghapus semua sesi kehadiran untuk enrollment tertentu.
    Akan men-trigger cascade delete pada tabel lecturer_attendance dan attendance_records.
    """
    count = (
        db.query(AttendanceSession)
        .filter(AttendanceSession.enrollment_id == enrollment_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    return count


def regenerate_sessions_for_enrollment(db: Session, enrollment_id: str) -> dict[str, object]:
    """
    Menghapus semua sesi lama dan membuat sesi baru berdasarkan jadwal enrollment.
    """
    delete_sessions_for_enrollment(db, enrollment_id)
    return generate_sessions_for_enrollment(db, enrollment_id)


def generate_sessions_for_enrollment(db: Session, enrollment_id: str) -> dict[str, object]:
    from datetime import timedelta
    
    enrollment = db.query(Enrollment).filter(Enrollment.id == enrollment_id).first()
    if not enrollment:
        raise HTTPException(status_code=404, detail="Enrollment tidak ditemukan")

    period = enrollment.academic_period
    if not period:
        raise HTTPException(status_code=400, detail="Enrollment ini tidak memiliki Academic Period")

    # Mapping DayOfWeek enum to weekday integer (Monday=0, Sunday=6)
    day_mapping = {
        DayOfWeek.MONDAY: 0,
        DayOfWeek.TUESDAY: 1,
        DayOfWeek.WEDNESDAY: 2,
        DayOfWeek.THURSDAY: 3,
        DayOfWeek.FRIDAY: 4
    }
    
    target_weekday = day_mapping.get(enrollment.day_of_week)
    if target_weekday is None:
        raise HTTPException(status_code=400, detail="Day of week tidak valid")

    # Ambil semua tanggal yang sesuai dari start_date sampai end_date
    available_dates = []
    current_date = period.start_date
    while current_date <= period.end_date:
        if current_date.weekday() == target_weekday:
            available_dates.append(current_date)
        current_date += timedelta(days=1)

    if len(available_dates) < period.total_meetings:
        raise HTTPException(
            status_code=400, 
            detail=f"Jumlah hari {enrollment.day_of_week.value} tersedia ({len(available_dates)}) "
                   f"kurang dari total pertemuan yang diminta ({period.total_meetings})"
        )

    # Batasi sesuai total_meetings
    session_dates = available_dates[:period.total_meetings]
    
    created_sessions = []
    existing_sessions = []

    for i, session_date in enumerate(session_dates, 1):
        # Cek apakah session sudah ada
        existing = (
            db.query(AttendanceSession)
            .filter(
                AttendanceSession.enrollment_id == enrollment_id,
                AttendanceSession.date == session_date
            )
            .first()
        )
        
        if existing:
            # Update meeting_number jika belum diset
            if existing.meeting_number != i:
                existing.meeting_number = i
                db.commit()
            existing_sessions.append(existing)
            continue

        new_session = AttendanceSession(
            enrollment_id=enrollment_id,
            date=session_date,
            meeting_number=i,
            start_time=enrollment.start_time,
            end_time=enrollment.end_time,
            status=resolve_session_status(session_date, enrollment.end_time),
            online_or_offline="offline" # Default
        )
        db.add(new_session)
        created_sessions.append(new_session)

    try:
        db.commit()
        for s in created_sessions:
            db.refresh(s)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Gagal generate sessions karena terjadi duplikasi")

    return {
        "enrollment_id": enrollment_id,
        "academic_period": period.name,
        "total_meetings": period.total_meetings,
        "created_count": len(created_sessions),
        "existing_count": len(existing_sessions),
        "sessions": created_sessions + existing_sessions
    }


def generate_attendance_sessions(
    db: Session,
    *,
    target_date: date_type | None = None,
) -> dict[str, object]:
    target_date = target_date or now_wib().date()
    day_of_week = DayOfWeek.from_date(target_date)

    enrollments = (
        db.query(Enrollment)
        .filter(Enrollment.day_of_week == day_of_week)
        .order_by(Enrollment.start_time.asc(), Enrollment.id.asc())
        .all()
    )

    created_sessions: list[AttendanceSession] = []
    existing_sessions: list[AttendanceSession] = []

    for enrollment in enrollments:
        existing = (
            db.query(AttendanceSession)
            .filter(
                AttendanceSession.enrollment_id == enrollment.id,
                AttendanceSession.date == target_date,
            )
            .first()
        )
        if existing:
            existing_sessions.append(existing)
            continue

        item = AttendanceSession(
            enrollment_id=enrollment.id,
            date=target_date,
            start_time=enrollment.start_time,
            end_time=enrollment.end_time,
            status=resolve_session_status(target_date, enrollment.end_time),
        )
        db.add(item)

        try:
            db.commit()
            db.refresh(item)
            created_sessions.append(item)
        except IntegrityError:
            db.rollback()
            duplicate = (
                db.query(AttendanceSession)
                .filter(
                    AttendanceSession.enrollment_id == enrollment.id,
                    AttendanceSession.date == target_date,
                )
                .first()
            )
            if duplicate:
                existing_sessions.append(duplicate)
                continue

            raise HTTPException(
                status_code=409,
                detail="Gagal membuat attendance session karena terjadi duplikasi data.",
            )

    all_sessions = get_sessions_for_date(db, target_date)

    return {
        "date": target_date.isoformat(),
        "day_of_week": day_of_week.value,
        "day_of_week_label": day_of_week.label,
        "created_count": len(created_sessions),
        "existing_count": len(existing_sessions),
        "created_sessions": created_sessions,
        "existing_sessions": existing_sessions,
        "sessions": all_sessions,
    }


def get_today_sessions_summary(db: Session) -> list[dict]:
    """
    Mengambil ringkasan sesi hari ini beserta status kehadiran dosen.
    Status sesi: UPCOMING, ONGOING, FINISHED.
    """
    from models.lecturer_attendance import LecturerAttendance
    
    now = now_wib()
    today = now.date()
    sessions = get_sessions_for_date(db, today)
    
    results = []
    for s in sessions:
        # Determine logical status
        start_at = datetime.combine(today, s.start_time)
        end_at = datetime.combine(today, s.end_time)
        
        if now < start_at:
            logical_status = "UPCOMING"
        elif start_at <= now <= end_at:
            logical_status = "ONGOING"
        else:
            logical_status = "FINISHED"
            
        # Get attendance info
        att = db.query(LecturerAttendance).filter_by(session_id=s.id).first()
        if att:
            attendance_status = att.status.value.upper() if att.status else "NOT DETECTED"
            last_seen = att.last_seen_at.strftime("%H:%M") if att.last_seen_at else None
        else:
            attendance_status = "NOT DETECTED"
            last_seen = None
            
        results.append({
            "id": s.id,
            "date": s.date.isoformat() if s.date else None,
            "meeting_number": s.meeting_number,
            "start_time": s.start_time.strftime("%H:%M") if s.start_time else None,
            "end_time": s.end_time.strftime("%H:%M") if s.end_time else None,
            "course_name": s.course_name,
            "lecturer_name": s.lecturer_name,
            "room": s.room,
            "study_program": s.study_program,
            "logical_status": logical_status,
            "attendance_status": attendance_status,
            "last_seen": last_seen,
        })
        
    return results
