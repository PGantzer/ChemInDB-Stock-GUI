"""Stock update from an uploaded file: no web routes here."""
import json
import logging
import queue
import threading
from collections.abc import Callable, Iterator
from re import fullmatch
from time import sleep

import pandas as pd
from pubchempy import get_compounds
from sqlalchemy import select

from chython import smiles
from chemindb.database import update_similarity_index
from chemindb_stock.database import StoredChemical, BarcodeToCAS, CAStoSMILES, User, ModificationStamp

from .common import cas_regex, parse_entry_date
from .config import FILE_FORMAT
from .file_formats import COLUMNS
from .db import session

logger = logging.getLogger(__name__)

def server_event(kind: str, **data) -> str:
    """One server-sent event: a JSON message with its type ('log', 'progress', 'result' or 'error')."""
    return f"data: {json.dumps({'type': kind, **data})}\n\n"


def stream_job(job: Iterator[str], on_finish: Callable[[], None]) -> Iterator[str]:
    """
    Run job in a background thread and return its messages as they come.
    The job finishes even if the browser disconnects; on_finish is called at the end, whatever happens.
    """
    messages = queue.Queue()

    def worker():
        try:
            for message in job:
                messages.put(message)
        except Exception as e:
            logger.exception('File update failed')
            messages.put(server_event('error', text=f'Unexpected error, the update stopped: {e}'))
        finally:
            on_finish()
            messages.put(None)

    threading.Thread(target=worker, daemon=True).start()

    def read():
        while (message := messages.get()) is not None:
            yield message
    return read()


def process_upload(df: pd.DataFrame, admin_barcode: str, filename: str) -> Iterator[str]:
    """Update the stock from the rows of an uploaded file, yielding progress messages."""
    entries_good, entries_bad, excel_file_barcodes = [], [], []
    total = len(df)
    yield server_event('log', text=f'Reading {filename}: {total} rows')

    for n, (i, row) in enumerate(df.iterrows(), start=1):
        yield server_event('progress', step='Reading rows', done=n, total=total)
        line = FILE_FORMAT.line(i)
        c = 'no barcode'
        try:
            barcode = row['barcode']
            if pd.isna(barcode) or not barcode.strip():
                raise ValueError("No barcode for substance")
            c = barcode.strip()
            excel_file_barcodes.append(c)

            with session() as s:
                if barcode2cas := s.scalar(select(BarcodeToCAS).where(BarcodeToCAS.barcode == c)):
                    row['CAS'] = barcode2cas.cas
                if pd.isna(row['CAS']) or not row['CAS'].strip():
                    raise ValueError("No CAS provided nor barcode to CAS correspondence")
                row['CAS'] = row['CAS'].strip()
                if not fullmatch(cas_regex, row['CAS']):
                    raise ValueError(f"Invalid CAS {row['CAS']}")

                smi = s.scalar(select(CAStoSMILES).filter(CAStoSMILES.cas == row['CAS']))
                if smi:
                    smi = smi.smiles
                else:
                    yield server_event('log', text=f'Line {line} - {c}: asking PubChem for CAS {row["CAS"]}')
                    try:
                        if comp := get_compounds(row["CAS"], 'name'):
                            smi = comp[0].smiles
                            s.add(CAStoSMILES(cas=row["CAS"], smiles=smi))
                            s.commit()
                            logger.info(f"We got smiles from Pubchem for compound {row['CAS']} {smi}")
                    except Exception as e:
                        logger.warning(f"Error fetching Pubchem SMILES for {row['CAS']}: {e}")
                    sleep(1)

            if not smi:
                raise ValueError('No CAS to SMILES correspondence in both local database and PubChem')
            a = smiles(smi)
            if not a:
                raise ValueError(f"No SMILES for substance {c}")
            try:
                a.canonicalize()
            except Exception:
                a.canonicalize()
            a.neutralize()
            a.clean2d()
            properties = {}
            for x in COLUMNS:
                value = row[x]
                if pd.isna(value) or (isinstance(value, str) and not value.strip()):
                    if x in ("quantity", "entry_date"):
                        raise ValueError(f"No {COLUMNS[x]}")
                    value = "N/A"
                elif isinstance(value, str):
                    value = value.strip()
                properties[x] = value
            properties["entry_date"] = parse_entry_date(properties["entry_date"])
            entries_good.append((line, c, a, properties))
        except Exception as e:
            logger.warning(f"Some error in line {line}, {c}: {e}")
            entries_bad.append((line, c, e))
            yield server_event('log', text=f'Line {line} - {c}: {e}')

    if not excel_file_barcodes:
        yield server_event('error', text='No barcode found in the file: nothing was changed.')
        return
    yield server_event('log', text=f'File read: {len(entries_good)} rows to save, {len(entries_bad)} with errors')

    with session() as s:
        user = User.get(admin_barcode, s)
        not_in_file = s.scalars(select(StoredChemical)
                                .where(StoredChemical.status != 'Unavailable')
                                .where(StoredChemical.barcode.not_in(excel_file_barcodes))).all()
        for sc in not_in_file:
            sc.status = "Unavailable"
            sc.create_log("Unavailable by file update", user, s, commit=False)
        back_in_file = s.scalars(select(StoredChemical)
                                 .where(StoredChemical.status == 'Unavailable')
                                 .where(StoredChemical.barcode.in_(excel_file_barcodes))).all()
        for sc in back_in_file:
            sc.status = "Available"
            sc.create_log("Available by file update", user, s, commit=False)
        s.commit()
    yield server_event('log', text=f'{len(not_in_file)} containers not in the file set to Unavailable, '
                          f'{len(back_in_file)} back in the file set to Available')

    nb_saved = 0
    for n, (line, c, structure, properties) in enumerate(entries_good, start=1):
        yield server_event('progress', step='Saving', done=n, total=len(entries_good))
        try:
            upload_properties(structure=structure, properties=properties, user_barcode=admin_barcode)
            nb_saved += 1
        except Exception as e:
            logger.warning(f"Could not save line {line}, {c}: {e}")
            entries_bad.append((line, c, e))
            yield server_event('log', text=f'Line {line} - {c}: not saved: {e}')

    if nb_saved:
        yield server_event('log', text='Updating the similarity index...')
        with session() as s:
            update_similarity_index(s)
            s.commit()

    with session() as s:
        s.add(ModificationStamp(fileName=filename, db='stockdb'))
        s.commit()

    report = f'There were {nb_saved + len(entries_bad)} entries, {len(entries_bad)} of them were not processed due to errors.'
    if entries_bad:
        report += "\n\nFollowing line(s) have problems:\n\n"
        for line, barcode, error in sorted(entries_bad, key=lambda x: x[0]):
            report += f"* Line {line} - {barcode}: {error}\n"
    logger.info(report)
    yield server_event('result', text=report)


def upload_properties(structure, properties, user_barcode):
    for k in properties.keys():
        if k not in COLUMNS:
            raise ValueError(f"Property {k} is not valid for DB")
    barcode = properties.get("barcode")
    if not barcode:
        raise ValueError("Barcode is not given for substance, error")
    with session() as s:
        if usr := User.get(user_barcode, s):
            if subst := StoredChemical.get(barcode, s): #Modifications
                for k, v in properties.items():
                    old = getattr(subst, k)
                    if old != v:
                        setattr(subst, k, v)
                        subst.create_log(f"Updated {COLUMNS[k]}: {old} -> {v}", usr, s, commit=False)
            else: #New structure
                StoredChemical([(x, None) for x in structure.split()], s, usr, **properties)
            s.commit()
        else:
            raise ValueError("No user")
