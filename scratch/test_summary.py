import os
import sys
from datetime import date

# Add current directory to path
sys.path.append(os.getcwd())

from extensions import get_db_context
from services.attendance_session_service import get_today_sessions_summary, now_wib

with get_db_context() as db:
    now = now_wib()
    today = now.date()
    print(f"Current Time (WIB): {now}")
    print(f"Today's Date: {today}")
    
    data = get_today_sessions_summary(db)
    print(f"Summary Sessions returned: {len(data)}")
    for s in data:
        print(f"ID: {s['id']}, Date: {s['date']}, Course: {s['course_name']}")
