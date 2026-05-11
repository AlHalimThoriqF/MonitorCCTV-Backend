import sys
import os
sys.path.append(os.getcwd())

from extensions import engine
from sqlalchemy import text

try:
    with engine.connect() as conn:
        # Check if table exists
        result = conn.execute(text("SHOW TABLES LIKE 'user_contacts'")).fetchone()
        print(f"Table exists: {result is not None}")
        
        if result is None:
            print("Creating table...")
            ddl = """
            CREATE TABLE user_contacts (
                id VARCHAR(36) NOT NULL, 
                user_id VARCHAR(100) NOT NULL, 
                contact JSON, 
                today_status TEXT, 
                PRIMARY KEY (id), 
                UNIQUE (user_id), 
                CONSTRAINT user_contacts_ibfk_1 FOREIGN KEY(user_id) REFERENCES users (username) ON DELETE CASCADE ON UPDATE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """
            conn.execute(text(ddl))
            conn.commit()
            print("Table created.")
        else:
            print("Table already exists.")
except Exception as e:
    print(f"Error: {e}")
