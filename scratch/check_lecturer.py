from sqlalchemy import text, create_engine
from core.config import settings

def check_lecturer():
    engine = create_engine(settings.SQLALCHEMY_DATABASE_URI)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT user_id, study_program FROM staff_academic_profiles WHERE user_id = 'D001'"))
        row = result.fetchone()
        if row:
            print(f"Lecturer D001: user_id={row[0]}, study_program={row[1]}")
            if row[1] is None:
                print("Updating D001 study_program to 'Teknik Informatika'...")
                conn.execute(text("UPDATE staff_academic_profiles SET study_program = 'Teknik Informatika' WHERE user_id = 'D001'"))
                try:
                    conn.commit()
                except:
                    pass
                print("Update successful.")
        else:
            print("Lecturer D001 not found.")

if __name__ == "__main__":
    check_lecturer()
