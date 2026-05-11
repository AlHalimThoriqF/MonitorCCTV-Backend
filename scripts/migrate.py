import sys
from pathlib import Path

from alembic import command
from alembic.config import Config as AlembicConfig

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


def build_alembic_config() -> AlembicConfig:
    root_dir = ROOT_DIR
    alembic_ini = root_dir / "migrations" / "alembic.ini"
    config = AlembicConfig(str(alembic_ini))
    config.set_main_option("script_location", str(root_dir / "migrations"))
    return config


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "upgrade"
    target = sys.argv[2] if len(sys.argv) > 2 else "head"
    config = build_alembic_config()

    if action == "upgrade":
        command.upgrade(config, target)
    elif action == "downgrade":
        command.downgrade(config, target)
    elif action == "current":
        command.current(config)
    elif action == "history":
        command.history(config)
    elif action == "revision":
        message = sys.argv[2] if len(sys.argv) > 2 else "auto"
        command.revision(config, autogenerate=True, message=message)
    else:
        raise SystemExit(
            "Gunakan: python scripts/migrate.py [upgrade|downgrade|current|history|revision] [target/message]"
        )


if __name__ == "__main__":
    main()
