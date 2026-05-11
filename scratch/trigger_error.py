import sys
import os
from sqlalchemy.orm import Session
from extensions import get_db_context
from models.enrollment import Enrollment

sys.path.append(os.path.abspath(os.path.join(os.getcwd(), "..")))

try:
    with get_db_context() as db:
        print("Querying enrollments...")
        items = db.query(Enrollment).all()
        print(f"Found {len(items)} enrollments.")
        if len(items) > 0:
            item = items[0]
            print(f"Item 0: {item.id}, Course: {item.course_id}")
            try:
                print(f"Item 0 Semester: {item.semester}")
            except AttributeError:
                print("Item has no semester attribute (Correct).")
except Exception as e:
    import traceback
    traceback.print_exc()
