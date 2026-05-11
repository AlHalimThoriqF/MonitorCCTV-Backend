import sys
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from core.config import Config, build_database_server_uri


def main():
    engine = create_engine(build_database_server_uri(), future=True, pool_pre_ping=True)
    db_name = Config.DB_NAME.replace("`", "")

    with engine.begin() as connection:
        connection.execute(
            text(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        )

    print(f"Database `{Config.DB_NAME}` siap digunakan.")


if __name__ == "__main__":
    main()
