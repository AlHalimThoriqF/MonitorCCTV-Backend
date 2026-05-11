from extensions import get_db_context
from models import AcademicPeriod

try:
    with get_db_context() as session:
        periods = session.query(AcademicPeriod).all()
        print(f"Found {len(periods)} periods")
        for p in periods:
            print(p.to_dict())
except Exception as e:
    print(f"Error: {e}")
