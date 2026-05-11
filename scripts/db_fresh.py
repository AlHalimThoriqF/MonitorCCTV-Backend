import sys
import os
from pathlib import Path

# Tambahkan root directory ke sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sqlalchemy import text
from core.database import engine, Base, SessionLocal
import models  # Memastikan semua model terdaftar di Base.metadata
from seeders.database_seeder import DatabaseSeeder

def fresh_database():
    print("Memulai proses 'Migrate Fresh'...")
    
    # 1. Drop all tables
    print("Menghapus semua tabel...")
    with engine.connect() as conn:
        # Nonaktifkan check foreign key sementara untuk mempermudah drop
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0;"))
        
        # Ambil daftar tabel
        result = conn.execute(text("SHOW TABLES;"))
        tables = [row[0] for row in result]
        
        for table in tables:
            print(f"   - Menghapus tabel: {table}")
            conn.execute(text(f"DROP TABLE IF EXISTS `{table}`;"))
        
        # Aktifkan kembali check foreign key
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1;"))
        conn.commit()

    # 2. Create all tables from models
    print("Membuat ulang tabel berdasarkan model terbaru...")
    Base.metadata.create_all(bind=engine)
    print("Schema database berhasil diperbarui.")

    # 3. Seed database
    print("Mengisi data awal (Seeding)...")
    session = SessionLocal()
    try:
        seeder = DatabaseSeeder()
        result = seeder.run(session)
        print(f"Seeding selesai: {result.created} data dibuat, {result.updated} data diperbarui.")
    except Exception as e:
        print(f"Error saat seeding: {e}")
        session.rollback()
    finally:
        session.close()

if __name__ == "__main__":
    fresh_database()
    print("Database siap digunakan!")
