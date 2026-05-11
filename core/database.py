import time

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
    Index,
    create_engine,
)
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from core.config import Config

ENGINE_OPTIONS = {
    "future": True,
    "pool_pre_ping": True,
    "pool_recycle": 3600,
    "pool_size": 20,      # Tingkatkan dari standar 5
    "max_overflow": 10,   # Izinkan tambahan hingga 10 jika sibuk
}


def create_db_engine():
    return create_engine(Config.SQLALCHEMY_DATABASE_URI, **ENGINE_OPTIONS)


def wait_for_db(url, retries=10, delay=2):
    for i in range(retries):
        try:
            temp_engine = create_engine(url, **ENGINE_OPTIONS)
            with temp_engine.connect():
                print("DB Connected")
                return
        except OperationalError:
            print(f"DB not ready, retry {i + 1}/{retries}...")
            time.sleep(delay)

    raise Exception("Database tidak bisa diakses setelah beberapa percobaan")


engine = create_db_engine()
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)
Base = declarative_base()


class SQLAlchemyCompat:
    Model = Base
    Column = Column
    String = String
    Text = Text
    Integer = Integer
    SmallInteger = SmallInteger
    Float = Float
    Boolean = Boolean
    Date = Date
    DateTime = DateTime
    Time = Time
    Enum = Enum
    JSON = JSON
    ForeignKey = ForeignKey
    UniqueConstraint = UniqueConstraint
    Index = Index
    relationship = staticmethod(relationship)
    engine = engine


db = SQLAlchemyCompat()


def get_db():
    db_session = SessionLocal()
    try:
        yield db_session
    finally:
        db_session.close()


from contextlib import contextmanager

@contextmanager
def get_db_context():
    """Context manager untuk digunakan di background threads (bukan FastAPI Depends)."""
    db_session = SessionLocal()
    try:
        yield db_session
        db_session.commit()
    except Exception:
        db_session.rollback()
        raise
    finally:
        db_session.close()
