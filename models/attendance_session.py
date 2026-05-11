import uuid
from datetime import datetime

from extensions import db
from models.enums import AttendanceSessionStatus


def _format_time(value):
    if not value:
        return None
    return value.strftime("%H:%M")


class AttendanceSession(db.Model):
    __tablename__ = "attendance_sessions"
    __table_args__ = (
        db.UniqueConstraint("enrollment_id", "date", name="uq_attendance_session_enrollment_date"),
    )

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    enrollment_id = db.Column(
        db.String(36),
        db.ForeignKey("enrollments.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    date = db.Column(db.Date, nullable=False)
    meeting_number = db.Column(db.Integer, nullable=True)  # 1-16
    online_or_offline = db.Column(db.String(10), nullable=True) # online or offline
    detail_room = db.Column(db.String(50), nullable=True) # tambahan materi yang akan diajarkan (online/offline)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)
    status = db.Column(
        db.Enum(AttendanceSessionStatus),
        nullable=False,
        default=AttendanceSessionStatus.OPEN,
    )
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    enrollment = db.relationship("Enrollment", back_populates="attendance_sessions")

    @property
    def course(self):
        return self.enrollment.course if self.enrollment else None

    @property
    def lecturer(self):
        return self.enrollment.lecturer if self.enrollment else None

    @property
    def course_id(self):
        return self.enrollment.course_id if self.enrollment else None

    @property
    def course_name(self):
        return self.enrollment.course.course_name if self.enrollment and self.enrollment.course else None

    @property
    def course_code(self):
        return self.enrollment.course.course_code if self.enrollment and self.enrollment.course else None

    @property
    def study_program(self):
        return self.enrollment.course.study_program if self.enrollment and self.enrollment.course else None

    @property
    def lecturer_id(self):
        return self.enrollment.lecturer_id if self.enrollment else None

    @property
    def lecturer_name(self):
        return self.enrollment.lecturer.full_name if self.enrollment and self.enrollment.lecturer else None

    @property
    def day_of_week(self):
        return self.enrollment.day_of_week.value if self.enrollment and self.enrollment.day_of_week else None

    @property
    def day_of_week_label(self):
        return self.enrollment.day_of_week_label if self.enrollment else None

    @property
    def room(self):
        return self.enrollment.room if self.enrollment else None

    @property
    def session_date(self):
        return self.date

    @property
    def start_at(self):
        if not self.date or not self.start_time:
            return None
        return datetime.combine(self.date, self.start_time)

    @property
    def end_at(self):
        if not self.date or not self.end_time:
            return None
        return datetime.combine(self.date, self.end_time)
