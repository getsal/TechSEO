FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    TECHSEO_DB_PATH=/app/techseo.duckdb

WORKDIR /app

COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY configs ./configs
COPY techseo.duckdb ./techseo.duckdb

EXPOSE 8010

CMD ["uvicorn", "techseo_intelligence.api.app:app", "--host", "0.0.0.0", "--port", "8010"]
