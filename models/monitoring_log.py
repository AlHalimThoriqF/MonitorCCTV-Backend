import uuid
from datetime import datetime
from sqlalchemy import Column, String, DateTime, Float, ForeignKey, Integer
from extensions import db
import pytz
from datetime import timedelta

def get_jakarta_now():
    WIB = pytz.timezone("Asia/Jakarta")
    return datetime.now(WIB).replace(tzinfo=None)

class MonitoringLog(db.Model):
    __tablename__ = "monitoring_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(100), ForeignKey("users.username", ondelete="CASCADE"), nullable=False)
    camera_id = Column(String(36), ForeignKey("cctv_cameras.id", ondelete="SET NULL"), nullable=True)
    
    # Denormalized fields to preserve history
    camera_name = Column(String(100), nullable=True)
    camera_location = Column(String(255), nullable=True)

    first_seen = Column(DateTime, default=get_jakarta_now, nullable=False)
    last_seen = Column(DateTime, default=get_jakarta_now, nullable=False)
    duration_seconds = Column(Integer, default=0, nullable=False)
    
    similarity_score = Column(Float, nullable=False)
    snapshot_path = Column(String(255), nullable=True)

    # Relationships
    user = db.relationship("User", backref="monitoring_logs")
    camera = db.relationship("CctvCamera", backref="monitoring_logs", lazy="joined")

    @property
    def user_name(self):
        return self.user.full_name if self.user else None

    @property
    def camera_area(self):
        return self.camera_location

    @property
    def first_seen_at(self):
        return self.first_seen

    @property
    def last_seen_at(self):
        return self.last_seen

    @property
    def snapshot_url(self):
        if not self.snapshot_path:
            return None
        # monitoring snapshot_path stores "uploads/monitoring/filename.jpg"
        return f"/api/{self.snapshot_path}"
