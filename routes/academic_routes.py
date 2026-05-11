from datetime import date as date_type
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from constants.rooms import ROOM_LIST
from extensions import get_db
from models.attendance_session import AttendanceSession
from models.course import Course
from models.enrollment import Enrollment
from models.user import User
from models.enums import AttendanceSessionStatus, DayOfWeek, UserRole
from routes.auth_routes import require_auth
from routes.route_utils import (
    _clean,
    _get_or_404,
    _normalize_study_program_input,
    _parse_date,
    _parse_time,
    _save,
)
from services.attendance_session_service import (
    generate_sessions_for_enrollment,
    get_sessions_for_date,
    refresh_session_statuses,
    resolve_session_status,
)
from schemas.academic import (
    CourseResponse, CourseListResponse, CourseDetailResponse,
    EnrollmentResponse, EnrollmentListResponse, EnrollmentDetailResponse, EnrollmentOptionsResponse,
    AcademicPeriodResponse, AcademicPeriodListResponse, AcademicPeriodDetailResponse
)
from schemas.attendance import AttendanceSessionListResponse, AttendanceSessionDetailResponse

router = APIRouter(tags=["academic"])


def _get_lecturer_or_404(session: Session, lecturer_id: str) -> User:
    lecturer = _get_or_404(session, User, lecturer_id, "Lecturer")
    if lecturer.role != UserRole.academic_staff:
        raise HTTPException(status_code=400, detail="User yang dipilih bukan dosen.")
    return lecturer


def _parse_day_of_week(value) -> DayOfWeek:
    if not value:
        raise HTTPException(status_code=400, detail="Field day_of_week wajib diisi.")

    try:
        return DayOfWeek.coerce(value)
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Nilai day_of_week tidak valid.") from error


def _resolve_end_time(data, start_time, course: Course | None = None):
    explicit_end_time = data.get("end_time")
    if explicit_end_time:
        end_time = _parse_time(explicit_end_time, "end_time")
    else:
        sks_source = data.get("sks") or (course.sks if course else None)
        try:
            sks_value = int(sks_source)
        except (TypeError, ValueError) as error:
            raise HTTPException(
                status_code=400,
                detail="Field end_time wajib diisi atau sediakan sks/course.sks untuk menghitung durasi kelas.",
            ) from error

        if sks_value <= 0:
            raise HTTPException(status_code=400, detail="Nilai sks harus lebih besar dari 0.")

        computed_end = datetime.combine(date_type.today(), start_time) + timedelta(minutes=sks_value * 50)
        end_time = computed_end.time().replace(microsecond=0)

    if end_time <= start_time:
        raise HTTPException(status_code=400, detail="Field end_time harus lebih besar dari start_time.")

    return end_time


def _build_enrollment_payload(session: Session, data):
    course_id = _clean(data.get("course_id"))
    lecturer_id = _clean(data.get("lecturer_id"))
    start_time = _parse_time(data.get("start_time") or data.get("jam"), "start_time")

    if not course_id:
        raise HTTPException(status_code=400, detail="Field course_id wajib diisi.")
    if not lecturer_id:
        raise HTTPException(status_code=400, detail="Field lecturer_id wajib diisi.")
    if not start_time:
        raise HTTPException(status_code=400, detail="Field start_time wajib diisi.")

    course = _get_or_404(session, Course, course_id, "Course")

    payload = {
        "course_id": course_id,
        "lecturer_id": lecturer_id,
        "day_of_week": _parse_day_of_week(data.get("day_of_week") or data.get("hari")),
        "start_time": start_time,
        "end_time": _resolve_end_time(data, start_time, course),
        "room": _clean(data.get("room") or data.get("ruang")),
        "class_type": _clean(data.get("class_type") or data.get("kelas")),
        "class_status": _clean(data.get("class_status") or data.get("status_kelas")),

        "period_id": _clean(data.get("period_id")),
        "keterangan": _clean(data.get("keterangan")),
    }
    return payload


def _resolve_enrollment_for_session(session: Session, data) -> Enrollment:
    enrollment_id = _clean(data.get("enrollment_id"))
    if enrollment_id:
        return _get_or_404(session, Enrollment, enrollment_id, "Enrollment")

    course_id = _clean(data.get("course_id"))
    lecturer_id = _clean(data.get("lecturer_id"))
    session_date = _parse_date(data.get("date") or data.get("session_date"), "date")

    if not course_id or not lecturer_id:
        raise HTTPException(
            status_code=400,
            detail="Field enrollment_id wajib diisi, atau kirim kombinasi course_id dan lecturer_id.",
        )

    query = session.query(Enrollment).filter(
        Enrollment.course_id == course_id,
        Enrollment.lecturer_id == lecturer_id,
    )

    if session_date:
        query = query.filter(Enrollment.day_of_week == DayOfWeek.from_date(session_date))

    matches = query.order_by(Enrollment.start_time.asc()).all()
    if not matches:
        raise HTTPException(status_code=404, detail="Enrollment untuk sesi tersebut tidak ditemukan.")
    if len(matches) > 1:
        raise HTTPException(
            status_code=400,
            detail="Terdapat lebih dari satu enrollment yang cocok. Gunakan enrollment_id secara eksplisit.",
        )

    return matches[0]


def _build_session_payload(session: Session, data):
    enrollment = _resolve_enrollment_for_session(session, data)
    session_date = _parse_date(data.get("date") or data.get("session_date"), "date")
    if not session_date:
        raise HTTPException(status_code=400, detail="Field date wajib diisi.")

    start_time = _parse_time(data.get("start_time"), "start_time") or enrollment.start_time
    end_time = _parse_time(data.get("end_time"), "end_time") or enrollment.end_time

    if end_time <= start_time:
        raise HTTPException(status_code=400, detail="Field end_time harus lebih besar dari start_time.")

    status_raw = _clean(data.get("status"))
    try:
        status = (
            AttendanceSessionStatus(status_raw.upper())
            if status_raw
            else resolve_session_status(session_date, end_time)
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail="Nilai status session tidak valid.") from error

    return {
        "enrollment": enrollment,
        "payload": {
            "enrollment_id": enrollment.id,
            "date": session_date,
            "start_time": start_time,
            "end_time": end_time,
            "status": status,
            "online_or_offline": _clean(data.get("online_or_offline")) or "offline",
            "detail_room": _clean(data.get("detail_room")),
        },
    }


@router.get("/rooms")
def get_rooms(_: object = Depends(require_auth())):
    return {"rooms": ROOM_LIST}


@router.get("/courses", response_model=CourseListResponse)
def get_courses(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    return {"courses": session.query(Course).all()}


@router.post("/courses", response_model=CourseDetailResponse)
async def create_course(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    data = await request.json()
    item = Course(
        course_name=_clean(data.get("course_name")),
        course_code=_clean(data.get("course_code")),
        sks=int(data.get("sks") or 0),
        semester=int(data.get("semester") or 1),
        study_program=_normalize_study_program_input(data),
    )
    session.add(item)
    _save(session, "Kode mata kuliah sudah digunakan.")
    return {"message": "Course berhasil ditambahkan.", "course": item}


@router.put("/courses/{item_id}", response_model=CourseDetailResponse)
async def update_course(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, Course, item_id, "Course")
    data = await request.json()
    item.course_name = _clean(data.get("course_name")) or item.course_name
    item.course_code = _clean(data.get("course_code")) or item.course_code
    if "sks" in data:
        item.sks = int(data.get("sks") or 0)
    if "semester" in data:
        item.semester = int(data.get("semester") or 1)
    if "study_program" in data:
        item.study_program = _normalize_study_program_input(data)
    _save(session, "Course gagal diperbarui karena kode sudah digunakan.")
    return {"message": "Course berhasil diperbarui.", "course": item}


@router.delete("/courses/{item_id}")
def delete_course(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, Course, item_id, "Course")
    session.delete(item)
    session.commit()
    return {"message": "Course berhasil dihapus."}


@router.get("/sessions", response_model=AttendanceSessionListResponse)
def get_sessions(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    items = (
        session.query(AttendanceSession)
        .order_by(AttendanceSession.date.desc(), AttendanceSession.start_time.asc())
        .all()
    )
    refresh_session_statuses(session, items)
    return {"sessions": items}


@router.post("/sessions", response_model=AttendanceSessionDetailResponse)
async def create_session(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    data = await request.json()
    resolved = _build_session_payload(session, data)
    item = AttendanceSession(**resolved["payload"])
    session.add(item)
    _save(session, "Session dengan enrollment dan tanggal tersebut sudah terdaftar.")
    return {"message": "Session berhasil ditambahkan.", "session": item}


@router.put("/sessions/{item_id}", response_model=AttendanceSessionDetailResponse)
async def update_session(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, AttendanceSession, item_id, "Session")
    data = await request.json()

    merged_data = {
        "enrollment_id": data.get("enrollment_id", item.enrollment_id),
        "course_id": data.get("course_id", item.course_id),
        "lecturer_id": data.get("lecturer_id", item.lecturer_id),
        "date": data.get("date", item.date.isoformat() if item.date else None),
        "start_time": data.get("start_time", item.start_time.strftime("%H:%M:%S") if item.start_time else None),
        "end_time": data.get("end_time", item.end_time.strftime("%H:%M:%S") if item.end_time else None),
        "status": data.get("status", item.status.value if item.status else None),
    }
    resolved = _build_session_payload(session, merged_data)

    item.enrollment_id = resolved["payload"]["enrollment_id"]
    item.date = resolved["payload"]["date"]
    item.start_time = resolved["payload"]["start_time"]
    item.end_time = resolved["payload"]["end_time"]
    item.status = resolved["payload"]["status"]
    item.online_or_offline = resolved["payload"]["online_or_offline"]
    item.detail_room = resolved["payload"]["detail_room"]
    _save(session, "Session gagal diperbarui karena terjadi duplikasi enrollment dan tanggal.")
    return {"message": "Session berhasil diperbarui.", "session": item}


@router.delete("/sessions/{item_id}")
def delete_session(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, AttendanceSession, item_id, "Session")
    session.delete(item)
    session.commit()
    return {"message": "Session berhasil dihapus."}


@router.get("/sessions/by-date/{session_date}", response_model=AttendanceSessionListResponse)
def get_sessions_by_date(
    session_date: str,
    _: object = Depends(require_auth()),
    session: Session = Depends(get_db),
):
    target_date = _parse_date(session_date, "session_date")
    return {"sessions": get_sessions_for_date(session, target_date)}


@router.get("/enrollments", response_model=EnrollmentListResponse)
def get_enrollments(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    items = session.query(Enrollment).order_by(Enrollment.day_of_week.asc(), Enrollment.start_time.asc()).all()
    return {"enrollments": items}


@router.get("/enrollments/options", response_model=EnrollmentOptionsResponse)
def get_enrollment_options(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    try:
        lecturer_options = [
            {"username": item.username, "full_name": item.full_name}
            for item in session.query(User).filter(User.role == UserRole.academic_staff).all()
        ]
        course_options = session.query(Course).all()
        from models.academic_period import AcademicPeriod
        period_options = session.query(AcademicPeriod).all()
        return {
            "room_list": ROOM_LIST,
            "day_list": [item.label for item in DayOfWeek],
            "day_options": [{"value": item.value, "label": item.label} for item in DayOfWeek],
            "status_kelas_list": ["teori", "praktikum"],
            "lecturers": lecturer_options,
            "courses": course_options,
            "academic_periods": period_options,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/enrollments", response_model=EnrollmentDetailResponse)
async def create_enrollment(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    data = await request.json()
    payload = _build_enrollment_payload(session, data)
    _get_lecturer_or_404(session, payload["lecturer_id"])
    _get_or_404(session, Course, payload["course_id"], "Course")
    item = Enrollment(**payload)
    session.add(item)
    _save(session, "Jadwal pengampu dengan hari dan jam yang sama sudah terdaftar.")
    
    # Auto-generate 16 sessions based on academic period
    generation_info = ""
    try:
        result = generate_sessions_for_enrollment(session, item.id)
        generation_info = f" Serta berhasil generate {result['created_count']} sesi absensi."
    except Exception as e:
        # We don't want to fail the enrollment creation if auto-generation fails,
        # but we should at least log it.
        print(f"[Warning] Gagal auto-generate sessions untuk enrollment {item.id}: {e}")
        generation_info = " Namun gagal generate sesi otomatis (cek Academic Period)."

    return {
        "message": f"Enrollment berhasil ditambahkan.{generation_info}",
        "enrollment": item
    }


@router.put("/enrollments/{item_id}", response_model=EnrollmentDetailResponse)
async def update_enrollment(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, Enrollment, item_id, "Enrollment")
    data = await request.json()
    merged_data = {
        "course_id": data.get("course_id", item.course_id),
        "lecturer_id": data.get("lecturer_id", item.lecturer_id),
        "day_of_week": data.get("day_of_week", item.day_of_week.value if item.day_of_week else None),
        "start_time": data.get("start_time", item.start_time.strftime("%H:%M:%S") if item.start_time else None),
        "end_time": data.get("end_time", item.end_time.strftime("%H:%M:%S") if item.end_time else None),
        "sks": data.get("sks", item.course.sks if item.course else None),
        "room": data.get("room", item.room),
        "class_type": data.get("class_type", item.class_type),
        "class_status": data.get("class_status", item.class_status),

        "period_id": data.get("period_id", item.period_id),
        "keterangan": data.get("keterangan", item.keterangan),
    }
    payload = _build_enrollment_payload(session, merged_data)
    _get_lecturer_or_404(session, payload["lecturer_id"])
    _get_or_404(session, Course, payload["course_id"], "Course")

    item.course_id = payload["course_id"]
    item.lecturer_id = payload["lecturer_id"]
    item.day_of_week = payload["day_of_week"]
    item.start_time = payload["start_time"]
    item.end_time = payload["end_time"]
    item.room = payload["room"]
    item.class_type = payload["class_type"]
    item.class_status = payload["class_status"]

    item.period_id = payload["period_id"]
    item.keterangan = payload["keterangan"]
    _save(session, "Enrollment gagal diperbarui karena jadwal dosen duplikat.")
    return {"message": "Enrollment berhasil diperbarui.", "enrollment": item}


@router.delete("/enrollments/{item_id}")
def delete_enrollment(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    item = _get_or_404(session, Enrollment, item_id, "Enrollment")
    session.delete(item)
    session.commit()
    return {"message": "Enrollment berhasil dihapus."}


@router.post("/enrollments/{item_id}/generate-sessions", response_model=dict)
def generate_enrollment_sessions(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    try:
        result = generate_sessions_for_enrollment(session, item_id)
        return {
            "message": f"Berhasil generate {result['created_count']} session baru.",
            "data": result,
        }
    except HTTPException:
        raise
    except Exception as error:
        session.rollback()
        raise HTTPException(status_code=500, detail=f"Gagal generate session: {error}") from error


# --- ACADEMIC PERIOD MANAGEMENT ---

@router.get("/academic-periods", response_model=AcademicPeriodListResponse)
def get_academic_periods(_: object = Depends(require_auth()), session: Session = Depends(get_db)):
    from models.academic_period import AcademicPeriod
    items = session.query(AcademicPeriod).order_by(AcademicPeriod.start_date.desc()).all()
    return {"academic_periods": items}


@router.post("/academic-periods", response_model=AcademicPeriodDetailResponse)
async def create_academic_period(
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    from models.academic_period import AcademicPeriod
    data = await request.json()
    
    item = AcademicPeriod(
        name=data.get("name"),
        start_date=_parse_date(data.get("start_date"), "start_date"),
        end_date=_parse_date(data.get("end_date"), "end_date"),
        total_meetings=int(data.get("total_meetings", 16))
    )
    session.add(item)
    _save(session, "Gagal membuat periode akademik.")
    return {"message": "Periode akademik berhasil dibuat.", "academic_period": item}


@router.put("/academic-periods/{item_id}", response_model=AcademicPeriodDetailResponse)
async def update_academic_period(
    item_id: str,
    request: Request,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    from models.academic_period import AcademicPeriod
    item = _get_or_404(session, AcademicPeriod, item_id, "Academic Period")
    data = await request.json()
    
    if "name" in data: item.name = data["name"]
    if "start_date" in data: item.start_date = _parse_date(data["start_date"], "start_date")
    if "end_date" in data: item.end_date = _parse_date(data["end_date"], "end_date")
    if "total_meetings" in data: item.total_meetings = int(data["total_meetings"])
    
    _save(session, "Gagal memperbarui periode akademik.")
    return {"message": "Periode akademik berhasil diperbarui.", "academic_period": item}


@router.delete("/academic-periods/{item_id}")
def delete_academic_period(
    item_id: str,
    _: object = Depends(require_auth(["admin"])),
    session: Session = Depends(get_db),
):
    from models.academic_period import AcademicPeriod
    item = _get_or_404(session, AcademicPeriod, item_id, "Academic Period")
    session.delete(item)
    session.commit()
    return {"message": "Periode akademik berhasil dihapus."}
