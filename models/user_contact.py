import uuid
from extensions import db

class UserContact(db.Model):
    __tablename__ = "user_contacts"

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(100), db.ForeignKey("users.username", ondelete="CASCADE", onupdate="CASCADE"), unique=True, nullable=False)
    contact = db.Column(db.JSON, nullable=True, default={})
    today_status = db.Column(db.Text, nullable=True)

    user = db.relationship("User", back_populates="user_contact")

