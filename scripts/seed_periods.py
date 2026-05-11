from datetime import date
from extensions import db, get_db_context
from models import AcademicPeriod

def seed_academic_period():
    with get_db_context() as session:
        # Check if exists
        existing = session.query(AcademicPeriod).filter(AcademicPeriod.name == "2026 Genap").first()
        if existing:
            print("Academic Period already exists.")
            return

        period = AcademicPeriod(
            name="2026 Genap",
            start_date=date(2026, 2, 1),
            end_date=date(2026, 6, 30),
            total_meetings=16
        )
        session.add(period)
        session.commit()
        print(f"Created Academic Period: {period.name} (ID: {period.id})")

if __name__ == "__main__":
    seed_academic_period()
