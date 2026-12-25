# Image of ChemInDB-Stock-GUI, used by compose.yaml (see README, "Easy installation").

# Build
FROM python:3.13-slim AS build
ENV POETRY_VIRTUALENVS_IN_PROJECT=true \
    POETRY_NO_INTERACTION=1
# ChemInDB and ChemInDB-Stock come from PyPI, with the versions of poetry.lock
RUN pip install --no-cache-dir "poetry>=2,<3"
WORKDIR /app
# dependencies first: this step is only run again when they change
COPY pyproject.toml poetry.lock ./
RUN poetry install --only main && rm -rf /root/.cache
COPY . .
RUN .venv/bin/python scripts/fetch_staticfiles.py

# Run
FROM python:3.13-slim
RUN useradd --create-home --uid 1000 gui
COPY --from=build --chown=root:root /app /app
WORKDIR /app
USER gui
ENV PATH=/app/.venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    GUI_HOST=0.0.0.0 \
    GUI_PORT=8000
EXPOSE 8000
# create or migrate the tables, then start the GUI
CMD ["sh", "-c", "chemindb-stock-alembic upgrade heads && exec python -m wui"]