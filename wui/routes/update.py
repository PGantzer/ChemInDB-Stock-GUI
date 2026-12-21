"""Update page: upload of a stock file, with its progress streamed to the browser."""
import logging
from typing import Annotated

from fastapi import APIRouter, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse

from chemindb_stock.database import User

from ..common import get_last_update, templates
from ..config import FILE_FORMAT
from ..file_formats import COLUMNS
from ..db import release_upload_lock, session, try_upload_lock
from ..upload import process_upload, stream_job

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post("/update-stream")
def update_stream(admin_barcode: Annotated[str, Form()], upload_file: UploadFile):
    """Start a file update; the response streams its progress as server-sent events."""
    with session() as s:
        usr = User.get(admin_barcode, s)
        if not usr or not usr.is_admin:
            return JSONResponse({'error': 'Admin barcode not valid.'}, status_code=403)
        else:
            logger.info(f'User {usr.name} is uploading file {upload_file.filename!r}')
    if not upload_file.filename or not upload_file.filename.lower().endswith(FILE_FORMAT.extensions):
        return JSONResponse({'error': 'Expected a file ending in ' + ', '.join(FILE_FORMAT.extensions)}, status_code=400)
    try:   # read the file now: FastAPI closes it when this function returns
        df = FILE_FORMAT.read(upload_file.file)
    except Exception as e:
        return JSONResponse({'error': f'There was an error reading this file. {e}'}, status_code=400)
    if missing := set(COLUMNS) - set(df.columns):
        return JSONResponse({'error': 'Missing columns in the file: ' + ', '.join(sorted(missing))}, status_code=400)
    if (lock := try_upload_lock()) is None:
        return JSONResponse({'error': 'Another update is running, try again when it is finished.'}, status_code=409)
    return StreamingResponse(stream_job(process_upload(df, admin_barcode, upload_file.filename),
                                        on_finish=lambda: release_upload_lock(lock)),
                             media_type='text/event-stream',
                             headers={'Cache-Control': 'no-cache', 'X-Accel-Buffering': 'no'})


@router.get("/update", response_class=HTMLResponse)
def update_page(request: Request):
    return templates.TemplateResponse(request=request, name="update.html",
                                      context={'last_update': get_last_update(), 'file_format': FILE_FORMAT})
