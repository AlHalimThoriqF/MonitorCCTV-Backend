from sqlalchemy import text, create_engine
from core.config import settings

def fix():
    engine = create_engine(settings.SQLALCHEMY_DATABASE_URI)
    with engine.connect() as conn:
        print("Checking if study_program exists in staff_academic_profiles...")
        try:
            result = conn.execute(text("SHOW COLUMNS FROM staff_academic_profiles LIKE 'study_program'"))
            if result.fetchone():
                print("Column 'study_program' already exists.")
            else:
                print("Adding column 'study_program' to staff_academic_profiles...")
                conn.execute(text("ALTER TABLE staff_academic_profiles ADD COLUMN study_program VARCHAR(100) NULL"))
                # Note: conn.commit() is only needed if not using autocommit or if using a transaction
                # In many cases with engine.connect(), it might be needed.
                try:
                    conn.commit()
                except:
                    pass
                print("Column added successfully.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    fix()
