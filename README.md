# TechSEO Intelligence Hub

TechSEO Intelligence Hub is a LibreCrawl-first technical SEO audit app. It imports LibreCrawl CSV, issue CSV, and full JSON exports, normalizes them into a plugin-compatible contract, runs portable audit rules, stores results in DuckDB, and exports dashboard-ready and automation-ready reports.

The MVP is designed to prove senior technical SEO capability against recurring work such as crawlability, indexation, duplication, rendering, internal linking, hreflang, structured data, performance triage, and migration away from Excel/Power Query dashboards.

## Why This Exists

LibreCrawl already provides strong crawl data and an extensible JavaScript plugin model. This project adds a separate intelligence layer:

- repeatable multi-domain imports
- rule-based technical SEO scoring
- Grafana-friendly persistence
- JSON and Markdown outputs for n8n, Make, Zapier, LLMs, and MCP workflows
- a future migration path into a LibreCrawl browser plugin

See `docs/implementation-report.md` for the English portfolio report explaining why LibreCrawl was selected over a Screaming Frog-centered workflow, how the current Linux server crawl setup works, and how this can evolve into recurring monitoring automation.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Fill `.env` locally if you use optional integrations. Do not commit real API keys or secrets.

## CLI Usage

Run an analysis from the current LibreCrawl sample exports:

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli analyze \
  --json librecrawl_www.onlinecasinosdeutschland.de_2026-04-29T14-12-27.json \
  --issues librecrawl_issues_1777478247.csv \
  --domains igaming_url_list.tsv
```

Persist imported data and findings:

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli analyze \
  --db techseo.duckdb \
  --json librecrawl_www.onlinecasinosdeutschland.de_2026-04-29T14-12-27.json \
  --issues librecrawl_issues_1777478247.csv \
  --domains igaming_url_list.tsv
```

Export automation and LLM-ready reports:

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli export \
  --json librecrawl_www.onlinecasinosdeutschland.de_2026-04-29T14-12-27.json \
  --issues librecrawl_issues_1777478247.csv \
  --domains igaming_url_list.tsv \
  --out-dir reports
```

The export command writes:

- `summary.json`
- `findings.json`
- `findings.csv`
- `plugin-compatible-output.json`
- `llm-brief.md`

## API

After installing dependencies and running an analysis, start the local API:

```bash
PYTHONPATH=src python3 -m techseo_intelligence.cli serve --host 127.0.0.1 --port 8000
```

Endpoints:

- `GET /health`
- `GET /domains`
- `GET /issues`
- `GET /summary`

## Dashboard Direction

Grafana is the preferred dashboard layer. The database tables are intentionally simple:

- `urls`
- `links`
- `findings`
- `domain_registry`

Use `grafana/dashboard-outline.json` as the first dashboard specification for:

- Executive Overview
- Domain Health
- Issue Explorer
- Internal Links
- International SEO
- Performance

See `docs/grafana-setup.md` for the first local Grafana setup using the FastAPI endpoints as a JSON datasource.

The first importable dashboard template is available at `grafana/techseo-dashboard.json`.

You can provision the JSON API datasource and dashboard in one command:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin
```

The monitoring dashboard for recurring audits can be provisioned with:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-monitoring-dashboard.json
```

The Google Search Console-style indexation overview can be provisioned with:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-indexation-dashboard.json
```

The all-in-one command center combines monitoring, indexation, and issue exploration:

```bash
python3 scripts/provision_grafana.py \
  --grafana-url http://127.0.0.1:3000 \
  --api-url http://127.0.0.1:8010 \
  --username admin \
  --password admin \
  --dashboard grafana/techseo-command-center-dashboard.json
```

For a quick public experiment, deploy the FastAPI layer to Render as a Web Service using `render.yaml`. See `docs/render-deployment.md`.

For the recommended home-server deployment, use Docker Compose with Cloudflare Tunnel. See `docs/cloudflare-tunnel-deployment.md`.

## Cloudflare Tunnel Deployment

The recommended public demo path is Cloudflare Tunnel in front of the home Linux server:

```text
Cloudflare Access
  -> Cloudflare Tunnel
  -> Grafana Command Center
  -> FastAPI JSON endpoints
  -> DuckDB demo database
```

This keeps the crawler and DuckDB close to the LibreCrawl server, avoids opening inbound router ports, and still gives a shareable HTTPS dashboard for portfolio review.

## LibreCrawl Plugin Compatibility

The rule engine consumes the same high-level shape LibreCrawl passes to JavaScript plugins:

```json
{
  "urls": [],
  "links": [],
  "issues": [],
  "stats": {}
}
```

See `docs/plugin-contract.md` for the future `web/static/plugins/techseo-intelligence.js` contract.

The repository also includes an experimental dependency-free LibreCrawl plugin MVP:

```text
librecrawl-plugin/techseo-risk-lens.js
```

It produces a Health Score, indexability metrics, top risk findings, and an embeddable HTML panel from the same `urls` / `links` / `issues` / `stats` contract. The Python app remains the scheduled monitoring layer, while this plugin proves the native LibreCrawl extension direction.

Run a quick plugin smoke test:

```bash
node -e "const p=require('./librecrawl-plugin/techseo-risk-lens.js'); console.log(p.run({urls:[{url:'https://example.com',status_code:200,title:'Home'}],links:[]}));"
```

## Tests

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
```

The tests cover ingestion, core audit rules, summary generation, and the plugin-compatible contract shape.
