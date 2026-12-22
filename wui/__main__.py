"""Start the GUI with the host and port from .env: poetry run python -m wui"""
import os

import uvicorn
from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))   # real environment variables win, as in make_engine

if __name__ == '__main__':
    debug = os.environ.get('GUI_DEBUG', '').strip().lower() in ('1', 'true', 'yes', 'on')
    uvicorn.run('wui.main:app',
                host=os.environ.get('GUI_HOST', '127.0.0.1'),
                port=int(os.environ.get('GUI_PORT', '8000')),
                reload=debug,
                forwarded_allow_ips=os.environ.get('GUI_FORWARDED_ALLOW_IPS', '127.0.0.1'),
                root_path=os.environ.get('GUI_ROOT_PATH', ''),)
