"""Settings of the GUI, from the environment or the .env file."""
import logging
import os
from datetime import datetime, tzinfo
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import find_dotenv, load_dotenv

from .file_formats import load_file_format

load_dotenv(find_dotenv(usecwd=True))   # before reading any setting; real environment variables win, as in make_engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


def _local_tz() -> tzinfo:
    """Timezone for display and for dates read from CSV files: GUI_TIMEZONE (e.g. Asia/Tokyo), else the machine's."""
    name = os.environ.get('GUI_TIMEZONE')
    if not name:
        return datetime.now().astimezone().tzinfo
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise RuntimeError(f'GUI_TIMEZONE={name!r} is not a valid IANA timezone name, e.g. Asia/Tokyo or UTC')


LOCAL_TZ = _local_tz()
DEBUG = os.environ.get('GUI_DEBUG', '').strip().lower() in ('1', 'true', 'yes', 'on')
BASE_DIR = Path(__file__).resolve().parent
FILE_FORMAT = load_file_format(os.environ.get('GUI_FILE_FORMAT', 'wui.file_formats.simple:SimpleCSV'))
