from sqlalchemy import text
from core.database import engine

def add_columns():
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_email_verified BOOLEAN NOT NULL DEFAULT FALSE;"))
        except Exception as e:
            print("is_email_verified might already exist:", e)
        try:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_face_verified BOOLEAN NOT NULL DEFAULT FALSE;"))
        except Exception as e:
            print("is_face_verified might already exist:", e)
        try:
            conn.execute(text("ALTER TABLE users ADD COLUMN email_otp VARCHAR(10) NULL;"))
        except Exception as e:
            print("email_otp might already exist:", e)
        conn.commit()

if __name__ == "__main__":
    add_columns()
    print("Migration complete")
