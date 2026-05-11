import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

try:
    from app.main import app
    from extensions import db
    from models.user_contact import UserContact
    
    with app.app_context():
        db.create_all()
        print("Database tables ensured.")
except Exception as e:
    print(f"Error: {e}")
