import os
import sys
from datetime import date

# Add current directory to path
sys.path.append(os.getcwd())

from extensions import get_db_context
from models.attendance_session import AttendanceSession
from services.attendance_session_service import now_wib, get_sessions_for_date

with get_db_context() as db:
    now = now_wib()
    today = now.date()
    print(f"Current Time (WIB): {now}")
    print(f"Today's Date: {today}")
    
    # Test filter manually
    print("\n--- Manual DB Query Test ---")
    query = db.query(AttendanceSession).filter(AttendanceSession.date == today)
    print(f"Query SQL: {query}")
    results = query.all()
    print(f"Manual filter results count: {len(results)}")
    
    # Test service function
    print("\n--- Service Function Test ---")
    sessions = get_sessions_for_date(db, today)
    print(f"Service function results count: {len(sessions)}")
    for s in sessions:
        print(f"ID: {s.id}, Date: {s.date}")

    # Print all dates in DB
    print("\n--- All dates in DB ---")
    all_sessions = db.query(AttendanceSession).all()
    for s in all_sessions:
        print(f"ID: {s.id}, Date: {s.date}, Matches Today: {s.date == today}")
