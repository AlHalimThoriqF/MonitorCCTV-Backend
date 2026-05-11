import uuid

from extensions import db


class StudentProfile(db.Model):
    __tablename__ = "student_profiles"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(100), db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"), unique=True, nullable=False)
    nim = db.Column(db.String(50), unique=True, nullable=False)
    study_program = db.Column(db.String(100), nullable=False)
    angkatan = db.Column(db.Integer, nullable=False)

    user = db.relationship("User", back_populates="student_profile")

    @property
    def full_name(self):
        return self.user.full_name if self.user else None

    @property
    def email(self):
        return self.user.email if self.user else None

    @property
    def phone(self):
        return self.user.phone if self.user else None

    @property
    def username(self):
        return self.user.username if self.user else self.user_id

    @property
    def is_active(self):
        return self.user.is_active if self.user else None

    @property
    def role(self):
        return self.user.role.value if self.user and self.user.role else None

    @property
    def gender(self):
        return self.user.gender.value if self.user and self.user.gender else None

