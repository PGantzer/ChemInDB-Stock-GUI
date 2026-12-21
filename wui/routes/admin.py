"""Admin pages: users, barcode to CAS and CAS to SMILES tables."""
import logging
from re import fullmatch
from typing import Annotated, Optional

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select, or_

from chython import smiles
from chemindb_stock.database import BarcodeToCAS, CAStoSMILES, User

from ..common import cas_regex, get_last_update, templates
from ..db import session

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/users", response_class=HTMLResponse)
def users_page_post(request: Request, admin_barcode: Annotated[str, Form()],
                    username: Annotated[str, Form()] = None, barcode: Annotated[str, Form()] = None,
                    new_admin: Annotated[bool, Form()] = False):
    error_message = None
    username = username.strip() if username else None
    barcode = barcode.strip() if barcode else None
    with session() as s:
        admin_usr = User.get(admin_barcode, s) if admin_barcode else None
        has_access = admin_usr is not None and admin_usr.is_admin
        if has_access:
            if username and barcode:
                if not s.scalars(select(User).where(or_(User.name == username, User.barcode == barcode))).first():
                    s.add(User(name=username, barcode=barcode, type='admin' if new_admin else 'user'))
                    s.commit()
                    logger.info(f"Admin {admin_usr.name} created user {username}")
                else:
                    error_message = "User name or barcode already exists."
        else:
            error_message = "Admin barcode not valid."
    return render_users_page(request, error_message, has_access)


def render_users_page(request: Request, error_message: Optional[str] = None, has_access: bool = False):
    with (session() as s):
        users_list = [{'User': u.name, 'Barcode': u.barcode, 'Admin': '☑️' if u.is_admin else ''}
                       for u in s.scalars(select(User))
                      ] if has_access else []

        return templates.TemplateResponse(
            request=request,
            name="users.html",
            context={'users_list': users_list, 'error_message': error_message, 'has_access': has_access,
                     'last_update': get_last_update(),},
        )


@router.get("/users", response_class=HTMLResponse)
def users_page(request: Request):
    return render_users_page(request)


@router.post("/barcode2cas", response_class=HTMLResponse)
def barcode2cas_page_post(request: Request, admin_barcode: Annotated[str, Form()],
                          barcode: Annotated[str, Form()] = None, cas: Annotated[str, Form()] = None):
    error_message = None
    cas = cas.strip() if cas else None
    barcode = barcode.strip() if barcode else None
    with session() as s:
        has_access = User.is_admin_from_barcode(admin_barcode, s)
        if has_access:
            if barcode and cas:
                if fullmatch(cas_regex, cas):
                    test = s.scalar(select(BarcodeToCAS).filter(BarcodeToCAS.barcode == barcode))
                    if not test:
                        s.add(BarcodeToCAS(barcode=barcode, cas=cas))
                        s.commit()
                    else:
                        error_message = f'Barcode is already assigned to CAS {test.cas}.'
                else:
                    error_message = f'CAS {cas} is invalid.'
        else:
            error_message = "Admin barcode not valid."
    return render_barcode2cas_page(request, error_message, has_access)


def render_barcode2cas_page(request: Request, error_message: Optional[str] = None, has_access: bool = False):
    with session() as s:
        barcode2cas_list = [{'barcode': u.barcode, 'cas': u.cas} for u in s.scalars(select(BarcodeToCAS))
                            ] if has_access else []

    return templates.TemplateResponse(
        request=request,
        name="barcode2cas.html",
        context={'barcode2cas_list': [x for x in reversed(barcode2cas_list)],
                 'error_message': error_message, 'has_access': has_access,
                 'last_update': get_last_update(),},
    )


@router.get("/barcode2cas", response_class=HTMLResponse)
def barcode2cas_page(request: Request):
    return render_barcode2cas_page(request)


@router.post("/cas2smiles", response_class=HTMLResponse)
def cas2smiles_page_post(request: Request, admin_barcode: Annotated[str, Form()],
                         cas: Annotated[str, Form()] = None, smi: Annotated[str, Form()] = None):
    error_message = None
    cas = cas.strip() if cas else None
    smi = smi.strip() if smi else None
    with session() as s:
        has_access = User.is_admin_from_barcode(admin_barcode, s)
        if has_access:
            if cas and smi:
                if fullmatch(cas_regex, cas):
                    test = s.scalar(select(CAStoSMILES).filter(CAStoSMILES.cas == cas))
                    if not test:
                        try:
                            a = smiles(smi)
                            try:
                                a.canonicalize()
                            except Exception:
                                a.canonicalize()
                            smi = str(a)
                        except Exception:
                            error_message = f'Invalid SMILES {smi}.'
                        else:
                            s.add(CAStoSMILES(cas=cas, smiles=smi))
                            s.commit()
                    else:
                        error_message = f'CAS is already assigned to SMILES {test.smiles}.'
                else:
                    error_message = f'CAS {cas} is invalid.'
        else:
            error_message = "Admin barcode not valid."
    return render_cas2smiles_page(request, error_message, has_access)


def render_cas2smiles_page(request: Request, error_message: Optional[str] = None, has_access: bool = False):
    with session() as s:
        cas2smiles_list = [{'cas': u.cas, 'smiles': u.smiles} for u in s.scalars(select(CAStoSMILES))
                           ] if has_access else []

    return templates.TemplateResponse(
        request=request,
        name="cas2smiles.html",
        context={'cas2smiles_list': [x for x in reversed(cas2smiles_list)],
                 'error_message': error_message, 'has_access': has_access,
                 'last_update': get_last_update(),},
    )


@router.get("/cas2smiles", response_class=HTMLResponse)
def cas2smiles_page(request: Request):
    return render_cas2smiles_page(request)
