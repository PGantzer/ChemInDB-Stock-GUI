from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .config import BASE_DIR, DEBUG
from .routes import admin, pages, search, substances, update

app = FastAPI() if DEBUG else FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
for module in (pages, search, substances, admin, update):
    app.include_router(module.router)
