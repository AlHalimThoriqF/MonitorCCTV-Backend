import uuid
from datetime import datetime

from extensions import db
from models.enums import AttendanceStatus
from models.camera import CctvCamera


class LecturerAttendance(db.Model):
    """
    Menyimpan data kehadiran dosen per sesi mengajar.
    Status ditentukan berdasarkan waktu pertama kali wajah dosen terdeteksi
    relatif terhadap waktu mulai sesi (toleransi 20 menit → TERLAMBAT).
    """
    __tablename__ = "lecturer_attendance"
    __table_args__ = (
        db.UniqueConstraint("session_id", "lecturer_id", name="unique_lecturer_per_session"),
    )

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    session_id = db.Column(
        db.String(36),
        db.ForeignKey("attendance_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    lecturer_id = db.Column(
        db.String(100),
        db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    # Kamera pertama yang mendeteksi wajah dosen (nullable: belum terdeteksi)
    camera_id = db.Column(
        db.String(36),
        db.ForeignKey("cctv_cameras.id", ondelete="SET NULL"),
        nullable=True,
    )
    # Denormalized fields to preserve history
    camera_name = db.Column(db.String(100), nullable=True)
    camera_location = db.Column(db.String(255), nullable=True)

    # HADIR / TERLAMBAT / TIDAK_HADIR
    status = db.Column(
        db.Enum(AttendanceStatus),
        nullable=False,
        default=AttendanceStatus.tidak_hadir,
    )

    # Waktu pertama wajah dosen terdeteksi (check-in)
    first_seen_at = db.Column(db.DateTime, nullable=True)

    # Waktu terakhir wajah dosen terlihat (check-out / last detection)
    last_seen_at = db.Column(db.DateTime, nullable=True)

    # Total durasi dosen terdeteksi dalam sesi (detik)
    total_duration_seconds = db.Column(db.Integer, nullable=False, default=0)

    # Snapshot frame saat deteksi terakhir
    face_snapshot_path = db.Column(db.Text, nullable=True)

    # Confidence score deteksi terbaik (cosine similarity)
    confidence_score = db.Column(db.Float, nullable=True)

    # True setelah sesi berakhir dan status dikunci
    finalized = db.Column(db.Boolean, nullable=False, default=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        db.DateTime,
        nullable=False,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
    )

    # Relationships
    session = db.relationship("AttendanceSession", backref="lecturer_attendances")
    lecturer = db.relationship("User", backref="lecturer_attendances")
    camera = db.relationship("CctvCamera", backref="detected_attendances", lazy="joined")

    @property
    def lecturer_name(self):
        return self.lecturer.full_name if self.lecturer else None

    @property
    def camera_area(self):
        return self.camera_location

    @property
    def snapshot_url(self):
        if not self.face_snapshot_path:
            return None
        # attendance snapshot_path stores only filename
        return f"/api/uploads/snapshots/{self.face_snapshot_path}"

