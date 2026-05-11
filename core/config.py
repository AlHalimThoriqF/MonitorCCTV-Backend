import os
import secrets
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv()


def build_database_uri() -> str:
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return database_url

    driver = os.getenv("DB_DRIVER", "pymysql")
    user = quote_plus(os.getenv("DB_USER", "root"))
    password_value = os.getenv("DB_PASSWORD", "")
    password = quote_plus(password_value)
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    database = os.getenv("DB_NAME", "smart_attendance_system")
    charset = os.getenv("DB_CHARSET", "utf8mb4")
    auth = f"{user}:{password}" if password_value else user
    return f"mysql+{driver}://{auth}@{host}:{port}/{database}?charset={charset}"


def build_database_server_uri() -> str:
    driver = os.getenv("DB_DRIVER", "pymysql")
    user = quote_plus(os.getenv("DB_USER", "root"))
    password_value = os.getenv("DB_PASSWORD", "")
    password = quote_plus(password_value)
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    charset = os.getenv("DB_CHARSET", "utf8mb4")
    auth = f"{user}:{password}" if password_value else user
    return f"mysql+{driver}://{auth}@{host}:{port}/?charset={charset}"


class Config:
    # Use a fixed secret key from environment variables to prevent session invalidation on restart
    SECRET_KEY = os.getenv("SECRET_KEY", "7b9d8c8e8f8a8b8c8d8e8f8a8b8c8d8e8f8a8b8c8d8e8f8a8b8c8d8e8f8a8b8c")
    JWT_EXPIRES_IN_SECONDS = int(os.getenv("JWT_EXPIRES_IN_SECONDS", "3600"))

    DB_DRIVER = os.getenv("DB_DRIVER", "pymysql")
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_NAME = os.getenv("DB_NAME", "smart_attendance_system")
    DB_CHARSET = os.getenv("DB_CHARSET", "utf8mb4")
    DATABASE_URL = os.getenv("DATABASE_URL")
    SQLALCHEMY_DATABASE_URI = build_database_uri()

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@monitorcctv.local")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin12345")
    ADMIN_NAME = os.getenv("ADMIN_NAME", "Administrator Monitor CCTV")
    ADMIN_NIP_NIM = os.getenv("ADMIN_NIP_NIM", "ADMIN001")
    ADMIN_PHONE = os.getenv("ADMIN_PHONE", "081234567890")

    # Face Recognition
    FACE_MODEL_NAME = os.getenv("FACE_MODEL_NAME", "buffalo_sc")
    FACE_MODEL_VERSION = os.getenv("FACE_MODEL_VERSION", "1.0")
    FACE_DETECTION_THRESHOLD = float(os.getenv("FACE_DETECTION_THRESHOLD", "0.7"))
    FACE_SIMILARITY_THRESHOLD = float(os.getenv("FACE_SIMILARITY_THRESHOLD", "0.40"))
    IP_ADDRESS = os.getenv("IP_ADDRESS", "0.0.0.0")
    AI_WORKER_URL = "http://127.0.0.1:8001"
    INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY", "secret_worker_key_123")

settings = Config()

