from sqlalchemy import text, create_engine
from core.config import settings

def revert():
    engine = create_engine(settings.SQLALCHEMY_DATABASE_URI)
    with engine.connect() as conn:
        print("Checking if study_program exists in staff_academic_profiles...")
        try:
            result = conn.execute(text("SHOW COLUMNS FROM staff_academic_profiles LIKE 'study_program'"))
            if result.fetchone():
                print("Removing column 'study_program' from staff_academic_profiles...")
                conn.execute(text("ALTER TABLE staff_academic_profiles DROP COLUMN study_program"))
                conn.commit()
                print("Column removed successfully.")
            else:
                print("Column 'study_program' does not exist.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    revert()
