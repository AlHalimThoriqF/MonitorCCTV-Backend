import sqlite3
import os

db_path = "cctv_monitor.db"
if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("UPDATE alembic_version SET version_num = '20260505_000014'")
        conn.commit()
        print("Updated alembic_version to 20260505_000014")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()
else:
    print("DB not found at root.")
