# Home groceries: backend

FastAPI and SQLite. The frontend lives in its own repo and calls this API at `/api`.

## Set up

```bash
uv venv && uv pip install -r requirements-dev.txt
```

## Run

```bash
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

Try the API at http://localhost:8000/docs.

## Test and lint

```bash
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/pytest
```

To fix most Ruff problems automatically: `.venv/bin/ruff check --fix . && .venv/bin/ruff format .`
