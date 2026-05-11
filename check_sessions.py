from extensions import db
from models.attendance_session import AttendanceSession
from models.enrollment import Enrollment
from datetime import datetime
import pytz

WIB = pytz.timezone("Asia/Jakarta")
today = datetime.now(WIB).date()

print(f"Checking sessions for date: {today}")

sessions = db.session.query(AttendanceSession).filter(AttendanceSession.date == today).all()
print(f"Total sessions in DB for today: {len(sessions)}")

for s in sessions:
    print(f"- Session ID: {s.id}, Course: {s.course_name}, Lecturer ID: {s.lecturer_id}")

enrollments = db.session.query(Enrollment).all()
print(f"Total enrollments: {len(enrollments)}")
for e in enrollments:
    print(f"- Enrollment: {e.id}, Day: {e.day_of_week.value}, Lecturer: {e.lecturer_id}")
