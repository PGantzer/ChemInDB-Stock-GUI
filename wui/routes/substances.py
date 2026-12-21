"""Structure pictures and the page of one container, with its status change."""
import logging
from functools import lru_cache
from re import search, sub
from typing import Annotated, Optional

from fastapi import APIRouter, Form, HTTPException, Request
from fastapi import Path as ApiPath
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import selectinload

from chemindb.database import Molecule, NonOrganic, SubstanceStructure, Substance
from chemindb_stock.database import StoredChemical, User, Log

from ..common import (get_last_update, get_quantity, INFO_COLUMNS, substance_possible_actions,
                      substance_status_symbols, templates)
from ..config import LOCAL_TZ
from ..db import session

logger = logging.getLogger(__name__)
router = APIRouter()

_picture_classes={'molecules': Molecule, 'substances': StoredChemical, 'nonorganics': NonOrganic}


@lru_cache(maxsize=10_000)
def get_picture_mol_sized(type_object: str, name_id: int, percentage: int):
    if type_object not in _picture_classes:
        raise HTTPException(status_code=404)
    with session() as s:
        obj = s.get(_picture_classes[type_object], name_id)
        if obj is None:
            raise HTTPException(status_code=404)
        r = obj.canonic_structure.structure.copy() if type_object == 'molecules' else obj.structure
        r.clean2d()
        depict = r.depict()
        if percentage and isinstance(percentage, int) and 0 <= percentage <= 100:
            if (se := search(r'<svg width="([0-9.]*?)cm" height="([0-9.]*?)cm"', depict)) is not None and len(se.groups()) == 2:
                width = float(se.group(1)) / 100 * percentage
                height = float(se.group(2)) / 100 * percentage
                depict = sub(r'<svg width="([0-9.]*?)cm" height="([0-9.]*?)cm"',
                             '<svg width="' + str(width) + 'cm" height="' + str(height) + 'cm"',
                             depict)
        return depict


@router.get("/pictures/{type_object}/{size}/{idx}.svg")
def get_picture_mol(request: Request, type_object: str, size: Annotated[int, ApiPath(ge=1, le=100)], idx: int):
    return Response(content = get_picture_mol_sized(type_object, idx, size),
                    media_type = "image/svg+xml",
                    headers={"Cache-Control": "public, max-age=604800, immutable",}, #7 days
                   )


@router.post("/substance/{item_id}", response_class=HTMLResponse)
def item_status_change(request: Request, item_id: int,
                       action: Annotated[str, Form()], barcode: Annotated[str, Form()]):
    error_message = None
    if action and action in substance_possible_actions and barcode:
        with session() as s:
            user = User.get(barcode, s)
            subs = s.get(StoredChemical, item_id)
            if subs is not None:
                if not isinstance(user, User):
                    error_message = "Barcode doesnt correspond to a valid user"
                else:
                    if subs.status == "Unavailable" and not user.is_admin:
                        error_message = "This product is empty and cannot be used"
                    else:
                        msg = f'{substance_possible_actions[action]} by {user.name}'
                        subs.create_log(msg, user, s, commit=False)
                        subs.status = substance_possible_actions[action]
                        s.commit()
                        logger.info(f'{subs.barcode}: {msg}, IP {request.client.host if request.client else "unknown"}')
    return render_item_detail_page(request, item_id, error_message)


def render_item_detail_page(request: Request, item_id: int, error_message: Optional[str] = None):
    with session() as s:
        components = selectinload(StoredChemical.substance).selectinload(Substance.components)
        substance = s.get(StoredChemical, item_id, options=[components.selectinload(SubstanceStructure.molecule),
                                                            components.selectinload(SubstanceStructure.non_organic),
                                                            selectinload(StoredChemical.logs).selectinload(Log.user)
                                                           ])
        if not isinstance(substance, StoredChemical):
            raise HTTPException(status_code=404, detail="Item not found")

        table_info = [{'Property': label, 'Value': str(getattr(substance, k))} for k, label in INFO_COLUMNS.items()]
        table_info += [{'Property': 'Quantity', 'Value': get_quantity(substance.quantity, substance.quantity_unit)},
                       {'Property': 'Entry date', 'Value': substance.entry_date.astimezone(LOCAL_TZ).strftime("%Y-%m-%d")},
                       {'Property': 'SMILES', 'Value': str(substance.structure)},]

        table_history = [{'Time': log.timestamp.astimezone(LOCAL_TZ).strftime("%Y/%m/%d %H:%M"),
                          'User': log.user.name, 'Action': log.text}
                         for log in reversed(substance.logs)]

        return templates.TemplateResponse(
            request=request,
            name="substance.html",
            context={'item': substance,
                     'status': f'{substance_status_symbols[substance.status]} {substance.status}',
                     'info': table_info,
                     'history': table_history,
                     'error_message': error_message,
                     'last_update': get_last_update(),
                     },
        )


@router.get("/substance/{item_id}", response_class=HTMLResponse)
def item_detail_page(request: Request, item_id: int):
    return render_item_detail_page(request, item_id)
