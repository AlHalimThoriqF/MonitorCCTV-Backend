import uuid
from datetime import datetime

from extensions import db


class FaceEmbedding(db.Model):
    __tablename__ = "face_embeddings"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(100), db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"), nullable=False, index=True)
    embedding_vector = db.Column(db.JSON, nullable=False)
    model_name = db.Column(db.String(100), nullable=False)
    model_version = db.Column(db.String(50), nullable=False)
    confidence_threshold = db.Column(db.Float, nullable=False)
    source_type = db.Column(db.String(32), nullable=False, default="original")
    quality_score = db.Column(db.Float, nullable=True)
    captured_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User", back_populates="embeddings")

