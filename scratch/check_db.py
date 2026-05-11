from extensions import engine
from sqlalchemy import text

try:
    with engine.connect() as conn:
        processes = conn.execute(text("SHOW PROCESSLIST")).fetchall()
        for p in processes:
            print(p)
except Exception as e:
    print(f"Error: {e}")
