import uuid
from datetime import datetime

from extensions import db
from models.enums import UserRole, Gender
from werkzeug.security import check_password_hash, generate_password_hash


class User(db.Model):
    __tablename__ = "users"

    username = db.Column(db.String(100), primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=True)
    phone = db.Column(db.String(30))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.Enum(UserRole), nullable=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    is_face_verified = db.Column(db.Boolean, nullable=False, default=False)
    token_version = db.Column(db.Integer, nullable=False, default=1)
    profile_image = db.Column(db.String(255), nullable=True)
    gender = db.Column(db.Enum(Gender), nullable=True)
    
    
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    student_profile = db.relationship("StudentProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    staff_academic_profile = db.relationship("StaffAcademicProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")
    teaching_enrollments = db.relationship(
        "Enrollment",
        back_populates="lecturer",
        cascade="all, delete-orphan",
    )
    embeddings = db.relationship("FaceEmbedding", back_populates="user", cascade="all, delete-orphan", passive_deletes=True, lazy="dynamic")
    user_contact = db.relationship("UserContact", back_populates="user", uselist=False, cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def photo(self):
        return f"/api/uploads/profiles/{self.profile_image}" if self.profile_image else None

    @property
    def structural_title(self):
        return self.staff_academic_profile.structural_title if self.staff_academic_profile else None

    @property
    def functional_title(self):
        return self.staff_academic_profile.functional_title if self.staff_academic_profile else None

    @property
    def employment_status(self):
        return self.staff_academic_profile.employment_status if self.staff_academic_profile else None

    @property
    def nidn(self):
        return self.staff_academic_profile.nidn if self.staff_academic_profile else None

    @property
    def nis(self):
        return self.staff_academic_profile.nis if self.staff_academic_profile else None

    @property
    def study_program(self):
        return self.student_profile.study_program if self.student_profile else None

    @property
    def nim(self):
        return self.student_profile.nim if self.student_profile else None

    @property
    def angkatan(self):
        return self.student_profile.angkatan if self.student_profile else None

    @property
    def contact(self):
        return self.user_contact.contact if self.user_contact else {}

    @property
    def today_status(self):
        return self.user_contact.today_status if self.user_contact else None
