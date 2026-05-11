import uuid

from extensions import db


class StaffAcademicProfile(db.Model):
    __tablename__ = "staff_academic_profiles"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(100), db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"), unique=True, nullable=False)
    nidn = db.Column(db.String(50), unique=True, nullable=False)
    nis = db.Column(db.String(50), unique=True, nullable=True)
    structural_title = db.Column(db.String(100), nullable=True)
    functional_title = db.Column(db.String(100), nullable=True)
    employment_status = db.Column(db.String(100), nullable=True)

    user = db.relationship("User", back_populates="staff_academic_profile")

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
