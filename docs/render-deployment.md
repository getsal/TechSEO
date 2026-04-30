# Render Deployment

This deployment publishes the TechSEO Intelligence FastAPI layer as a Render Web Service. The MVP keeps DuckDB as the bundled analytical database. Postgres migration can happen later.

## Service Type

Choose:

```text
Web Services
```

Do not choose Static Sites, Cron Jobs, Background Workers, Key Value, or Postgres for the FastAPI app.

## Render Settings

Use these values if configuring manually:

```text
Runtime: Python
Build Command: pip install -r requirements.txt
Start Command: PYTHONPATH=src TECHSEO_DB_PATH=techseo.duckdb uvicorn techseo_intelligence.api.app:app --host 0.0.0.0 --port $PORT
Health Check Path: /health
```

The repository also includes `render.yaml`, so Render can auto-detect the service.

## DuckDB MVP Notes

The deployment reads:

```text
techseo.duckdb
```

For the MVP, this file can be committed or uploaded with the project as a demo dataset. This is acceptable for a public experiment as long as the dataset does not contain secrets or private customer data.

Limitations:

- Render free instances have ephemeral disks.
- If the service writes a new DuckDB file at runtime, it may not persist across redeploys.
- For scheduled production monitoring, migrate to Postgres later.

Recommended later architecture:

```text
LibreCrawl scheduled crawl -> importer -> Postgres -> FastAPI -> Grafana
```

## After Deploy

Open:

```text
https://YOUR-RENDER-SERVICE.onrender.com/health
https://YOUR-RENDER-SERVICE.onrender.com/docs
https://YOUR-RENDER-SERVICE.onrender.com/grafana/stats
```

Use the Render URL as the Grafana JSON API datasource:

```text
https://YOUR-RENDER-SERVICE.onrender.com
```

Then provision the Grafana dashboard locally or in Grafana Cloud:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url https://YOUR-RENDER-SERVICE.onrender.com \
  --username admin \
  --password 'your-grafana-password' \
  --dashboard grafana/techseo-command-center-dashboard.json
```

