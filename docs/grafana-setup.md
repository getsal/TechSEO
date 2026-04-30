# Viewing TechSEO Intelligence Hub in Grafana

Grafana does not read SQLite or DuckDB files out of the box. The simplest MVP setup is:

```text
LibreCrawl export -> TechSEO CLI -> local DB -> FastAPI -> Grafana JSON API datasource
```

## 1. Install Python Dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Generate the Audit Database

Use the full LibreCrawl JSON when possible because it includes the link graph:

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli analyze \
  --json librecrawl_www.onlinecasinosdeutschland.de_2026-04-29T14-12-27.json \
  --issues librecrawl_issues_1777478247.csv \
  --domains igaming_url_list.tsv \
  --db techseo.duckdb
```

If DuckDB is not installed, the app falls back to SQLite while keeping the same file path.

## 3. Start the API

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli serve \
  --host 127.0.0.1 \
  --port 8000
```

Check:

```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/summary
```

## 4. Install a Grafana JSON Datasource Plugin

Grafana needs a JSON datasource plugin to read the FastAPI endpoints.

Recommended plugin:

```bash
grafana cli plugins install marcusolsson-json-datasource
```

Then restart Grafana:

```bash
brew services restart grafana
```

If Grafana is not running through Homebrew, start it manually:

```bash
grafana-server
```

Open:

```text
http://localhost:3000
```

Default local credentials are often:

```text
admin / admin
```

## 5. Add the Datasource

In Grafana:

1. Go to **Connections > Data sources**.
2. Add **JSON API**.
3. Set URL:

```text
http://127.0.0.1:8000
```

4. Save and test.

If panels show no numbers, check these two processes first:

```bash
lsof -nP -iTCP:3000 -sTCP:LISTEN
lsof -nP -iTCP:8010 -sTCP:LISTEN
```

Then open the API directly in a browser:

```text
http://127.0.0.1:8010/grafana/stats
http://127.0.0.1:8010/grafana/domain-health
http://127.0.0.1:8010/grafana/categories
```

If the API was started after the datasource test failed, go back to the JSON API datasource and click **Save & test** again. Grafana may keep showing empty panels until the datasource is tested or the dashboard is refreshed.

## 6. Suggested Panels

Use `grafana/dashboard-outline.json` as the dashboard structure.

You can also import the ready dashboard template:

```text
grafana/techseo-dashboard.json
```

Or provision the datasource and dashboard together from code:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin
```

For the recurring monitoring dashboard:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-monitoring-dashboard.json
```

For the Google Search Console-style indexation dashboard:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-indexation-dashboard.json
```

For the all-in-one command center:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-command-center-dashboard.json
```

If your Grafana password is no longer `admin`, pass the current password or set:

```bash
export GRAFANA_PASSWORD='your-password'
python3 scripts/provision_grafana.py
```

In Grafana:

1. Go to **Dashboards > New > Import**.
2. Upload `grafana/techseo-dashboard.json`.
3. Select the JSON API datasource connected to:

```text
http://127.0.0.1:8010
```

4. Click **Import**.

The template uses these Grafana-friendly endpoints:

```text
GET /grafana/stats
GET /grafana/domain-health
GET /grafana/categories
GET /grafana/rules?limit=20
GET /grafana/issues?limit=500
GET /grafana/run-history
GET /grafana/latest-delta
GET /grafana/domain-trends
GET /grafana/watchlist
GET /grafana/indexation/summary
GET /grafana/indexation/verdict
GET /grafana/indexation/robots
GET /grafana/indexation/fetch-state
GET /grafana/indexation/coverage
GET /grafana/indexation/indexing-state
GET /grafana/indexation/pages
GET /grafana/command/gauges
```

### Executive Overview

Endpoint:

```text
GET /summary
```

Use values from:

```text
database.urls
database.findings
database.errors
database.warnings
```

### Domain Health

Endpoint:

```text
GET /domains
```

Table columns:

```text
domain
url_count
http_errors
avg_response_time
```

### Issue Explorer

Endpoint:

```text
GET /issues?limit=500
```

Table columns:

```text
severity
category
rule_id
url
title
detail
recommendation
```

### Top Categories

Endpoint:

```text
GET /summary
```

Use:

```text
top_categories
```

### Top Rules

Endpoint:

```text
GET /summary
```

Use:

```text
top_rules
```

## Better Long-Term Grafana Setup

For a server deployment, Postgres is the better datasource than JSON API:

- Grafana supports Postgres natively.
- Scheduled crawls can append historical runs.
- Trend panels become easier.
- Alerts can trigger on SQL queries.

The recommended production direction is:

```text
Linux server LibreCrawl schedule -> TechSEO importer -> Postgres -> Grafana dashboards and alerts
```
