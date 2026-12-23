FROM python:3.13-slim AS base
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY alembic.ini .
COPY migrations migrations
COPY app app

# Used only by the Test stage in Jenkins, never deployed.
FROM base AS test
COPY requirements-dev.txt pytest.ini ruff.toml ./
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY tests tests
CMD ["pytest"]

# The image that runs on the server.
FROM base
# The running app never installs packages, so pip would only add vulnerabilities.
RUN pip uninstall -y pip && useradd --system app && mkdir /data && chown app /data
USER app
ENV DATABASE_URL=sqlite:////data/grocery.db
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
