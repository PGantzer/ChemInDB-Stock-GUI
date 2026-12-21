"""Searches by structure and by text, called from the search pages."""
import logging
from typing import Iterable

from fastapi import APIRouter, Form
from fastapi.responses import JSONResponse
from sqlalchemy import select, func, case, or_

from chython import smiles, MoleculeContainer
from chemindb.database import Molecule, SubstanceStructure
from chemindb_stock.database import StoredChemical

from ..common import output_substances_api
from ..db import session

logger = logging.getLogger(__name__)
router = APIRouter()

@router.get("/api/substances-of-mol/{mol_id}/{hide_unavailable}")
def items_api_get(mol_id:int, hide_unavailable:bool = False) -> list[dict]:
    # hide_unavailable = True if options == 'hide_unavailable' else False
    with session() as s:
        substance_ids = (select(SubstanceStructure.substance_id)
                         .where(SubstanceStructure.component_type == 'molecule',
                                SubstanceStructure.component_id == mol_id))
        stored = s.scalars(select(StoredChemical).where(StoredChemical.substance_id.in_(substance_ids))).all()
        return output_substances_api(stored, hide_unavailable)


@router.post("/search-molecule", response_class=JSONResponse)
def search_molecule(smi: str = Form(""), searchMethod: str = Form(""), options: list[str] = Form([]),):
    hide_unavailable = 'hide_unavailable' in options
    m = None
    found = []
    allowed_searchMethod = ['similarity', 'substructural', 'exact']

    with session() as s:
        if smi and searchMethod in allowed_searchMethod:
            try:
                se = smiles(smi)
                if not isinstance(se, MoleculeContainer):
                    return {"rows": [{'Structure': 'Reactions cannot be searched. Please input a single structure.'}]}
                try:
                    se.canonicalize()
                except Exception:
                    se.canonicalize()
            except Exception:
                return {"rows": [{'Structure': 'Invalid SMILES'}]}
            if se.connected_components_count > 1:
                return {"rows": [{'Structure': f'Please input a single structure. Got {se.connected_components_count} structures.'}]}

            if searchMethod == 'similarity':
                m = Molecule.similars(se, session=s)
            elif searchMethod == 'substructural':
                m = Molecule.substructures(se, session=s)
            elif searchMethod == 'exact':
                m = [(Molecule.get(s, se), None, None)]
        if isinstance(m, Iterable):
            try:
                mol_id_list = [mol.id for mol, _, _ in m if mol is not None]
                rows = s.execute(
                    select(
                        SubstanceStructure.component_id,
                        func.count(func.distinct(StoredChemical.id)).label("nb_stored"),
                        func.count(func.distinct(case(
                            (StoredChemical.status != "Unavailable", StoredChemical.id), else_=None,)
                        )).label("nb_available"),)
                    .join(StoredChemical, StoredChemical.substance_id == SubstanceStructure.substance_id)
                    .where((SubstanceStructure.component_type=='molecule')
                           & (SubstanceStructure.component_id.in_(mol_id_list)))
                    .group_by(SubstanceStructure.component_id)
                ).all()

                rows = {a: [a, b, c] for a, b, c in rows}
                for molecule_id, nb_stored, nb_available in [rows[x] for x in mol_id_list if x in rows]:
                    if nb_stored and (not hide_unavailable or nb_available):
                        found.append({'Structure': molecule_id, 'Nb': nb_available})

            except Exception as e:
                logger.warning(e)
    return {"rows": found if found else [{'Structure': 'No results'}],}


_text_columns = {'cas_no': StoredChemical.CAS, 'chemical_name': StoredChemical.chemical_name, 'barcode': StoredChemical.barcode}


@router.post("/api/text-search-process", response_class=JSONResponse)
def text_search_process(text_string: str = Form(""), options: list[str] = Form([]), searchMethod: str = Form("")):
    text_string = text_string.strip().lower()
    columns = [col for opt, col in _text_columns.items() if opt in options]
    if not text_string or not columns or searchMethod not in ('partial', 'exact'):
        return []
    if searchMethod == 'exact':
        conditions = [func.lower(col) == text_string for col in columns]
    else:
        conditions = [col.icontains(text_string, autoescape=True) for col in columns]   # % and _ are literal
    with session() as s:
        logger.info(f'{text_string} {options} {searchMethod}')
        return output_substances_api(s.scalars(select(StoredChemical).where(or_(*conditions))).all(),
                                     'hide_unavailable' in options)
