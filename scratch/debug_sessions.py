import os
import sys
from datetime import date

# Add current directory to path
sys.path.append(os.getcwd())

from extensions import get_db_context
from models.attendance_session import AttendanceSession
from services.attendance_session_service import now_wib

with get_db_context() as db:
    now = now_wib()
    today = now.date()
    print(f"Current Time (WIB): {now}")
    print(f"Today's Date: {today}")
    
    all_sessions = db.query(AttendanceSession).all()
    print(f"Total Sessions in DB: {len(all_sessions)}")
    
    for s in all_sessions:
        print(f"ID: {s.id}, Date: {s.date}, Course: {s.course_name if hasattr(s, 'course_name') else 'N/A'}")
    
    today_sessions = db.query(AttendanceSession).filter(AttendanceSession.date == today).all()
    print(f"Sessions for today ({today}): {len(today_sessions)}")
