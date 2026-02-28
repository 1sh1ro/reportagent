"""
Database connection and session management
"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from typing import Generator
import logging
from contextlib import contextmanager

from .config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


# Create engine
engine = create_engine(
    settings.database_url,
    poolclass=QueuePool,
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,
    echo=settings.debug,
)

# Create session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """
    Dependency for FastAPI to get database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def get_db_context():
    """
    Context manager for database sessions
    Usage:
        with get_db_context() as db:
            # use db
    """
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_db():
    """
    Initialize database - run schema files
    """
    import os
    from pathlib import Path

    sql_dir = Path(__file__).parent.parent / "sql"
    if not sql_dir.exists():
        logger.warning(f"SQL directory not found: {sql_dir}")
        return

    # Run SQL files in order
    sql_files = sorted(sql_dir.glob("*.sql"))
    for sql_file in sql_files:
        logger.info(f"Running SQL file: {sql_file.name}")
        with open(sql_file, "r") as f:
            sql = f.read()
        try:
            with engine.connect() as conn:
                # Execute each statement separately
                # Split by semicolon and filter empty
                statements = [
                    s.strip()
                    for s in sql.split(";")
                    if s.strip() and not s.strip().startswith("--")
                ]
                for stmt in statements:
                    if stmt:
                        try:
                            conn.execute(text(stmt))
                        except Exception as e:
                            # Ignore "already exists" errors
                            if "already exists" not in str(e):
                                logger.warning(f"Statement failed: {e}")
                conn.commit()
            logger.info(f"Completed: {sql_file.name}")
        except Exception as e:
            logger.error(f"Error running {sql_file.name}: {e}")

    logger.info("Database initialization complete")


def check_db_connection() -> bool:
    """
    Check if database connection is working
    """
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        logger.error(f"Database connection failed: {e}")
        return False


if __name__ == "__main__":
    # Test connection
    logging.basicConfig(level=logging.INFO)
    if check_db_connection():
        print("Database connection OK")
        init_db()
    else:
        print("Database connection FAILED")
