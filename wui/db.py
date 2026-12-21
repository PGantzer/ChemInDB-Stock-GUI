"""Database connection, sessions and the file update lock."""
import logging

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from chemindb_stock.dburl import make_engine

logger = logging.getLogger(__name__)

Engine = make_engine()   # loads .env

session = sessionmaker(bind=Engine, autoflush=False)

FILE_UPDATE_LOCK = "SELECT {}(hashtext('chemindb_stock_gui.file_update'))"


def try_upload_lock():
    conn = Engine.connect()
    try:
        locked = conn.scalar(text(FILE_UPDATE_LOCK.format('pg_try_advisory_lock')))
        conn.commit()
    except Exception:
        conn.close()
        raise
    if locked:
        return conn
    conn.close()
    return None


def release_upload_lock(conn) -> None:
    try:
        conn.execute(text(FILE_UPDATE_LOCK.format('pg_advisory_unlock')))
        conn.commit()
        conn.close()
    except Exception:
        logger.exception('Could not release the file update lock: closing its connection releases it')
        conn.invalidate()
