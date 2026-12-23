"""Worker container health probe: PostgreSQL, Redis and Celery control replies."""

from sqlalchemy import create_engine, text

from backend.core.config import get_settings
from backend.services.rate_limit import check_redis
from backend.worker import celery_app


def main() -> int:
    settings = get_settings()
    engine = create_engine(settings.sqlalchemy_database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        check_redis(settings)
        return 0 if celery_app.control.ping(timeout=3) else 1
    except Exception:  # noqa: BLE001 - toute panne (base, Redis, worker) = conteneur non sain
        return 1
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
