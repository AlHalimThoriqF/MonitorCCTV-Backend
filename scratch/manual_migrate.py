import os
import pymysql
from dotenv import load_dotenv

load_dotenv()

db_user = os.getenv("DB_USER", "root")
db_password = os.getenv("DB_PASSWORD", "")
db_host = os.getenv("DB_HOST", "localhost")
db_name = os.getenv("DB_NAME", "smart_attendance_system")

connection = pymysql.connect(
    host=db_host,
    user=db_user,
    password=db_password,
    database=db_name
)

try:
    with connection.cursor() as cursor:
        cursor.execute("SHOW TABLES;")
        tables = [t[0] for t in cursor.fetchall()]
        print(f"Tables in DB: {tables}")
        
        if "lecturer_monitorings" in tables:
            print("Renaming table lecturer_monitorings to monitoring_logs...")
            if "monitoring_logs" in tables:
                print("monitoring_logs already exists, dropping it first (fresh start)...")
                cursor.execute("DROP TABLE monitoring_logs;")
            cursor.execute("RENAME TABLE lecturer_monitorings TO monitoring_logs;")
        else:
            print("lecturer_monitorings not found. Checking if monitoring_logs is already there.")
            if "monitoring_logs" in tables:
                print("monitoring_logs already exists. Migration might be done.")
        
        print("Dropping table detection_logs...")
        cursor.execute("DROP TABLE IF EXISTS detection_logs;")
        
    connection.commit()
    print("Migration successful!")
except Exception as e:
    print(f"Migration failed: {e}")
finally:
    connection.close()
