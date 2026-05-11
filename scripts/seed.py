import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.database import SessionLocal
from seeders import DatabaseSeeder


def main():
    session = SessionLocal()
    try:
        result = DatabaseSeeder().run(session)
        print(
            f"Database seeding selesai. Created: {result.created}, Updated: {result.updated}"
        )
    finally:
        session.close()


if __name__ == "__main__":
    main()
