"""Shared by the routes: templates, constants and display helpers."""
import os
from datetime import datetime
from re import sub

from fastapi.templating import Jinja2Templates
from sqlalchemy import select, func

from chython import depict_settings
from chemindb_stock.database import ModificationStamp

from .config import BASE_DIR, LOCAL_TZ
from .db import session
from .file_formats import COLUMNS

depict_settings(aam=False)

templates = Jinja2Templates(directory=BASE_DIR / "templates")
templates.env.globals['site_title'] = os.environ.get('GUI_TITLE', 'Chemicals Storage')

substance_status_symbols = {'Used': "🟠",
                            'Available': "🟢",
                            'Unavailable': "🔴"}

substance_status_order = {'Used': 1,
                          'Available': 0,
                          'Unavailable': 2}

substance_possible_actions = {'use_substance': 'Used',
                              'free_substance': 'Available',
                              'empty_substance': 'Unavailable'}

INFO_COLUMNS = {k: v for k, v in COLUMNS.items() if k not in ('quantity', 'quantity_unit', 'entry_date')}

cas_regex = r'(\d{2,7}-\d\d-\d)'


def get_quantity(quantity, unit):
    return f"{quantity:.0f} "+unit


def parse_entry_date(value: str) -> datetime:
    return datetime.strptime(sub('[-.:]', '/', value.strip()), "%Y/%m/%d").replace(tzinfo=LOCAL_TZ)


def get_last_update():
    with session() as s:
        modstp = s.scalar(select(func.max(ModificationStamp.time)).where(ModificationStamp.db == 'stockdb'))
    return 'Updated ' + (modstp.astimezone(LOCAL_TZ).strftime('%Y/%m/%d %H:%M') if modstp else 'never')


def output_substances_api(substances, hide_unavailable:bool = False):
    substances = set(substances)
    if hide_unavailable:
        substances = [s for s in substances if s.status != "Unavailable"]
    data = [{
            'id': item.id,
            'barcode': f'{substance_status_symbols[item.status]} {item.barcode}',
            'name': item.chemical_name,
            'cas': item.CAS,
            'quantity': f'{item.quantity:.0f} {item.quantity_unit}',
            'location': item.storage_place,
            'entry': item.entry_date.astimezone(LOCAL_TZ).strftime("%Y-%m-%d"),
            'status': item.status,
        } for item in substances]
    data.sort(key=lambda x: x['entry'], reverse=True)
    data.sort(key=lambda x: (substance_status_order[x['status']], x['cas']))

    return data
