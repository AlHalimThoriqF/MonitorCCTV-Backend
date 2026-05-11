import uuid
from extensions import db

class AcademicPeriod(db.Model):
    __tablename__ = "academic_periods"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    total_meetings = db.Column(db.Integer, nullable=False, default=16)

    enrollments = db.relationship("Enrollment", back_populates="academic_period", cascade="all, delete-orphan")
