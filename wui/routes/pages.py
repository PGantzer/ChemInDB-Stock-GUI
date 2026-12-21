"""Search pages and the list of containers in use."""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from chemindb_stock.database import StoredChemical

from ..common import get_last_update, output_substances_api, templates
from ..db import session

router = APIRouter()

@router.get("/in-use", response_class=HTMLResponse)
def in_use_page(request: Request):
    with session() as s:
        substances_list = s.scalars(select(StoredChemical).filter(StoredChemical.status == 'Used')).all()
        substances_list = output_substances_api(substances_list, False) if len(substances_list) else []
    return templates.TemplateResponse(
        request=request,
        name="in-use.html",
        context={'substances_list': substances_list,
                 'last_update': get_last_update()},
    )


@router.get("/", response_class=HTMLResponse)
def home(request: Request):
    return text_search(request)


@router.get("/graphical-search", response_class=HTMLResponse)
def draw_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="graphical-search.html",
        context={'last_update': get_last_update(), },
    )


@router.get("/text-search", response_class=HTMLResponse)
def text_search(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="text-search.html",
        context={'last_update': get_last_update(), },
    )
