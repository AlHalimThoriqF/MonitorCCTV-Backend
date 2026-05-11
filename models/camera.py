import uuid

from extensions import db
# Removed status field as requested

class CctvCamera(db.Model):
    __tablename__ = "cctv_cameras"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    camera_name = db.Column(db.String(30), unique=True, nullable=False)
    location = db.Column(db.String(120), nullable=False)
    rtsp_url = db.Column(db.Text, nullable=False)
    coverage_type = db.Column(db.String(50), nullable=False, default="indoor")


