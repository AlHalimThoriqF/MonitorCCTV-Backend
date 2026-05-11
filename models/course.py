import uuid

from extensions import db


class Course(db.Model):
    __tablename__ = "courses"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    course_name = db.Column(db.String(150), nullable=False)
    course_code = db.Column(db.String(30), unique=True, nullable=False)
    study_program = db.Column(db.String(100), nullable=False)
    sks = db.Column(db.Integer, nullable=False, default=0)
    semester = db.Column(db.Integer, nullable=True)

    lecturer_enrollments = db.relationship(
        "Enrollment",
        back_populates="course",
        cascade="all, delete-orphan",
    )
