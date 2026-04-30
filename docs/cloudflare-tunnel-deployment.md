# Cloudflare Tunnel Deployment

This deployment keeps the crawler intelligence stack on a Linux server and exposes it through Cloudflare Tunnel.

## Architecture

```text
Linux server
  ├─ techseo-api  -> FastAPI + DuckDB
  ├─ grafana      -> provisioned dashboards
  └─ cloudflared  -> outbound-only Cloudflare Tunnel

Cloudflare
  ├─ https://techseo.example.com     -> http://grafana:3000
  └─ https://techseo-api.example.com -> http://techseo-api:8010
```

No inbound ports need to be opened on the home router.

## Cloudflare Setup

1. In Cloudflare Zero Trust, create a tunnel.
2. Choose **Docker** as the connector type.
3. Copy the generated tunnel token.
4. Add public hostnames:

```text
techseo.example.com      -> http://grafana:3000
techseo-api.example.com  -> http://techseo-api:8010
```

5. Add Cloudflare Access in front of `techseo.example.com` if this dashboard should not be public.

## Linux Server Setup

Clone the GitHub repository:

```bash
git clone https://github.com/YOUR-USER/YOUR-REPO.git
cd YOUR-REPO
```

Create `.env`:

```bash
cp .env.cloudflare.example .env
```

Fill in:

```text
CLOUDFLARE_TUNNEL_TOKEN=
GRAFANA_ADMIN_PASSWORD=
```

Start:

```bash
docker compose -f docker-compose.cloudflare.yml up -d --build
```

Check:

```bash
docker compose -f docker-compose.cloudflare.yml ps
docker compose -f docker-compose.cloudflare.yml logs -f cloudflared
```

## GitHub One-Click Deploy

The repository includes:

```text
.github/workflows/deploy-home-server.yml
```

Add these GitHub Actions secrets:

```text
SSH_HOST
SSH_USER
SSH_KEY
DEPLOY_PATH
CLOUDFLARE_TUNNEL_TOKEN
GRAFANA_ADMIN_USER
GRAFANA_ADMIN_PASSWORD
```

Then run:

```text
Actions -> Deploy to home Linux server -> Run workflow
```

The workflow syncs the repository to the Linux server, writes `.env`, and runs:

```bash
docker compose -f docker-compose.cloudflare.yml up -d --build
```

## Dashboards

Grafana is automatically provisioned with:

```text
TechSEO Command Center
TechSEO Indexation Overview
TechSEO Monitoring
```

The datasource is provisioned as:

```text
techseo-json-api -> http://techseo-api:8010
```

## MVP DuckDB Note

This deployment intentionally keeps DuckDB for the demo:

```text
techseo.duckdb
```

For ongoing production monitoring, migrate to Postgres later.
