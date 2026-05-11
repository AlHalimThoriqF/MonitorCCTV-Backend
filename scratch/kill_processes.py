import pymysql
import os
from dotenv import load_dotenv

load_dotenv()

db_user = os.getenv("DB_USER", "root")
db_password = os.getenv("DB_PASSWORD", "")
db_host = os.getenv("DB_HOST", "localhost")
db_name = os.getenv("DB_NAME", "smart_attendance_system")

conn = pymysql.connect(host=db_host, user=db_user, password=db_password, database=db_name)
cursor = conn.cursor()

try:
    cursor.execute("SHOW PROCESSLIST")
    processes = cursor.fetchall()
    my_id = conn.thread_id()
    
    for p in processes:
        pid = p[0]
        user = p[1]
        command = p[4]
        time = p[5]
        
        if pid != my_id and command == "Sleep" and time > 100:
            print(f"Killing process {pid} (Time: {time})")
            try:
                cursor.execute(f"KILL {pid}")
            except Exception as e:
                print(f"Failed to kill {pid}: {e}")
                
    conn.commit()
    print("Done cleaning up sleeping processes.")
except Exception as e:
    print(f"Error: {e}")
finally:
    conn.close()
