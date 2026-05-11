import sys
import os

# Add current directory to path
sys.path.append(os.getcwd())

try:
    from core.database import engine
    from models.user_contact import UserContact
    
    # Create the specific table
    UserContact.__table__.create(engine, checkfirst=True)
    print("UserContact table created/ensured.")
except Exception as e:
    print(f"Error: {e}")
