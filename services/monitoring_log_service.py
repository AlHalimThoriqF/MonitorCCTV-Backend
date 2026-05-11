import os
import cv2
import base64
import numpy as np
from datetime import datetime, timedelta
import pytz
from sqlalchemy.orm import Session
from sqlalchemy import desc
from models.monitoring_log import MonitoringLog
from models.user import User
from models.camera import CctvCamera
from services.realtime_service import event_broker

WIB = pytz.timezone("Asia/Jakarta")

def cleanup_logs(db: Session, days: int = 30):
    """Hapus data log monitoring yang lebih tua dari X hari."""
    # Use Jakarta time for threshold calculation since logs are stored in WIB
    now_jakarta = datetime.now(WIB).replace(tzinfo=None)
    threshold = now_jakarta - timedelta(days=days)
    deleted_count = (
        db.query(MonitoringLog)
        .filter(MonitoringLog.last_seen < threshold)
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted_count

def _cleanup_old_records(db: Session, user_id: str, max_keep: int = 5):
    """Delete oldest records and files if more than max_keep per user."""
    old_records = (
        db.query(MonitoringLog)
        .filter(MonitoringLog.user_id == user_id)
        .order_by(MonitoringLog.last_seen.desc())
        .offset(max_keep)
        .all()
    )
    
    for record in old_records:
        try:
            if record.snapshot_path:
                abs_path = os.path.join(os.getcwd(), record.snapshot_path)
                if os.path.exists(abs_path):
                    os.remove(abs_path)
            db.delete(record)
        except Exception as e:
            print(f"[ERROR] Failed to cleanup record {record.id}: {e}")
    
    if old_records:
        db.commit()

async def process_external_detection(db: Session, payload):
    """
    Process recognition result from AI Worker.
    payload: RecognitionPayload (from routes)
    """
    try:
        user_id = payload.user_id
        camera_id = payload.camera_id
        score = payload.confidence_score
        
        # Convert incoming UTC time from AI Worker to Jakarta Time
        dt_raw = datetime.fromisoformat(payload.detected_at)
        if dt_raw.tzinfo is None:
            dt_raw = pytz.utc.localize(dt_raw)
        detected_at = dt_raw.astimezone(WIB).replace(tzinfo=None)
        
        # Decode frame
        frame_data = base64.b64decode(payload.frame)
        nparr = np.frombuffer(frame_data, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # 1. Always Publish to Log Recognition (Real-time feedback)
        user_obj = None
        full_name = "Unknown"
        if user_id:
            user_obj = db.query(User).filter(User.username == user_id).first()
            if user_obj:
                full_name = user_obj.full_name

        event_broker.publish("face_recognition", {
            "user_id": user_id,
            "full_name": full_name,
            "camera_id": camera_id,
            "match_status": "MATCH" if user_id else "UNKNOWN",
            "confidence_score": score,
            "detected_at": detected_at.isoformat()
        })

        if not user_id:
            return True

        # 2. Process Monitoring Log
        await _handle_monitoring_log(db, user_id, full_name, camera_id, score, detected_at, frame)
        
        # 3. Process Attendance Sessions (if any active for this user)
        await _handle_attendance_session(db, user_id, full_name, camera_id, score, detected_at, frame)
        
        return True
    except Exception as e:
        print(f"[ERROR] process_external_detection: {e}")
        return False

async def _handle_monitoring_log(db, user_id, full_name, camera_id, score, detected_at, frame):
    """Update or create a monitoring log entry."""
    # Create folder if not exists
    safe_name = "".join([c if c.isalnum() or c in (' ', '_') else '' for c in full_name]).strip().replace(' ', '_')
    user_folder = os.path.join("uploads", "monitoring", "users", "staff_academic", safe_name)
    os.makedirs(user_folder, exist_ok=True)

    session_timeout = detected_at - timedelta(seconds=60)
    
    active_session = db.query(MonitoringLog).filter(
        MonitoringLog.user_id == user_id,
        MonitoringLog.camera_id == camera_id,
        MonitoringLog.last_seen >= session_timeout
    ).order_by(MonitoringLog.last_seen.desc()).first()

    cam_obj = db.query(CctvCamera).filter(CctvCamera.id == camera_id).first()
    camera_name = cam_obj.camera_name if cam_obj and cam_obj.camera_name else (cam_obj.location if cam_obj else camera_id)
    camera_area = cam_obj.location if cam_obj else "Unknown Area"

    if active_session:
        active_session.last_seen = detected_at
        duration = (active_session.last_seen - active_session.first_seen).total_seconds()
        active_session.duration_seconds = int(duration)
        
        if active_session.snapshot_path:
            cv2.imwrite(active_session.snapshot_path, frame)
            
        if score > active_session.similarity_score:
            active_session.similarity_score = score
        
        db.commit()
        
        event_broker.publish("lecturer_attendance", {
            "id": active_session.id,
            "user_id": active_session.user_id,
            "user_name": full_name,
            "camera_id": active_session.camera_id,
            "camera_name": camera_name,
            "camera_area": camera_area,
            "first_seen": active_session.first_seen.isoformat(),
            "last_seen": active_session.last_seen.isoformat(),
            "duration_seconds": active_session.duration_seconds,
            "similarity_score": active_session.similarity_score,
            "snapshot_path": active_session.snapshot_path,
        })
    else:
        timestamp_str = detected_at.strftime("%Y%m%d_%H%M%S")
        filename = f"{user_id}_{timestamp_str}.jpg"
        filepath = os.path.join(user_folder, filename)
        cv2.imwrite(filepath, frame)
        
        db_path = filepath.replace("\\", "/")
        
        new_session = MonitoringLog(
            user_id=user_id,
            camera_id=camera_id,
            camera_name=camera_name,
            camera_location=camera_area,
            first_seen=detected_at,
            last_seen=detected_at,
            duration_seconds=0,
            similarity_score=score,
            snapshot_path=db_path
        )
        db.add(new_session)
        db.commit()
        
        _cleanup_old_records(db, user_id, max_keep=5)
        
        event_broker.publish("lecturer_attendance", {
            "id": new_session.id,
            "user_id": new_session.user_id,
            "user_name": full_name,
            "camera_id": new_session.camera_id,
            "camera_name": camera_name,
            "camera_area": camera_area,
            "first_seen": new_session.first_seen.isoformat(),
            "last_seen": new_session.last_seen.isoformat(),
            "duration_seconds": new_session.duration_seconds,
            "similarity_score": new_session.similarity_score,
            "snapshot_path": new_session.snapshot_path,
        })

async def _handle_attendance_session(db, user_id, full_name, camera_id, score, detected_at, frame):
    """Update or create a LecturerAttendance entry for active sessions."""
    from models.attendance_session import AttendanceSession
    from models.lecturer_attendance import LecturerAttendance
    from models.enums import AttendanceStatus, AttendanceSessionStatus
    from fastapi.encoders import jsonable_encoder

    # Find active sessions for this lecturer
    now_date = detected_at.date()
    now_time = detected_at.time()
    
    active_sessions = db.query(AttendanceSession).filter(
        AttendanceSession.lecturer_id == user_id,
        AttendanceSession.status == AttendanceSessionStatus.OPEN,
        AttendanceSession.date == now_date,
        AttendanceSession.start_time <= now_time,
        AttendanceSession.end_time >= now_time
    ).all()

    if not active_sessions:
        return

    cam_obj = db.query(CctvCamera).filter(CctvCamera.id == camera_id).first()
    camera_area = cam_obj.location if cam_obj else "Unknown Area"

    for session in active_sessions:
        record = db.query(LecturerAttendance).filter_by(
            session_id=session.id, 
            lecturer_id=user_id
        ).first()

        is_new = record is None
        
        if is_new:
            # Determine status based on first detection time
            # Assuming 20 mins tolerance for "HADIR"
            start_dt = datetime.combine(session.date, session.start_time)
            late_deadline = start_dt + timedelta(minutes=20)
            status = AttendanceStatus.hadir if detected_at <= late_deadline else AttendanceStatus.terlambat

            snapshot_dir = "uploads/snapshots"
            os.makedirs(snapshot_dir, exist_ok=True)
            ts = detected_at.strftime("%Y%m%d_%H%M%S_%f")[:21]
            filename = f"{user_id}_{session.id[:8]}_{ts}.jpg"
            filepath = os.path.join(snapshot_dir, filename)
            cv2.imwrite(filepath, frame)

            record = LecturerAttendance(
                session_id=session.id,
                lecturer_id=user_id,
                camera_id=camera_id,
                camera_name=cam_obj.camera_name if cam_obj else camera_id,
                camera_location=camera_area,
                status=status,
                first_seen_at=detected_at,
                last_seen_at=detected_at,
                total_duration_seconds=0,
                face_snapshot_path=filename,
                confidence_score=round(score, 4),
                finalized=False,
            )
            db.add(record)
            db.flush()
        else:
            if record.first_seen_at:
                elapsed = (detected_at - record.first_seen_at).total_seconds()
                record.total_duration_seconds = int(max(elapsed, 0))
            record.last_seen_at = detected_at

            if score > (record.confidence_score or 0):
                record.confidence_score = round(score, 4)
                # Update snapshot
                snapshot_dir = "uploads/snapshots"
                filepath = os.path.join(snapshot_dir, record.face_snapshot_path)
                cv2.imwrite(filepath, frame)

        db.commit()
        
        payload = jsonable_encoder(record)
        event_broker.publish("lecturer_attendance", {
            **payload,
            "event_type": "detected" if is_new else "updated",
            "camera_area": camera_area,
            "user_name": full_name
        })
