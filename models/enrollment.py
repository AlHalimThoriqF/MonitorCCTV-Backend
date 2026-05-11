import uuid

from extensions import db
from models.enums import DayOfWeek


def _format_time(value):
    if not value:
        return None
    return value.strftime("%H:%M")


class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (
        db.UniqueConstraint(
            "course_id",
            "lecturer_id",
            "day_of_week",
            "start_time",
            "end_time",
            name="uq_enrollment_schedule",
        ),
        db.Index("idx_enrollment_course_id", "course_id"),
        db.Index("idx_enrollment_lecturer_id", "lecturer_id"),
    )

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    course_id = db.Column(db.String(36), db.ForeignKey("courses.id", ondelete="CASCADE"), nullable=False)
    lecturer_id = db.Column(
        db.String(100),
        db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
    )
    room = db.Column(db.String(50), nullable=False)
    class_type = db.Column(db.String(3), nullable=False)  # contoh a1,a2,a3,b1,b2,b3
    class_status = db.Column(db.String(10), nullable=False)  # praktikum or teori
    day_of_week = db.Column(db.Enum(DayOfWeek), nullable=False)

    period_id = db.Column(db.String(36), db.ForeignKey("academic_periods.id", ondelete="CASCADE"), nullable=True)
    keterangan = db.Column(db.Text, nullable=True)
    start_time = db.Column(db.Time, nullable=False)
    end_time = db.Column(db.Time, nullable=False)

    lecturer = db.relationship("User", back_populates="teaching_enrollments")
    course = db.relationship("Course", back_populates="lecturer_enrollments")
    academic_period = db.relationship("AcademicPeriod", back_populates="enrollments")
    attendance_sessions = db.relationship(
        "AttendanceSession",
        back_populates="enrollment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def day_of_week_label(self):
        return self.day_of_week.label if self.day_of_week else None

    @property
    def course_name(self):
        return self.course.course_name if self.course else None

    @property
    def course_code(self):
        return self.course.course_code if self.course else None

    @property
    def lecturer_name(self):
        return self.lecturer.full_name if self.lecturer else None
