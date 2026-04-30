from __future__ import annotations

import os
from pathlib import Path

try:
    from fastapi import FastAPI
except ImportError:  # pragma: no cover
    FastAPI = None  # type: ignore

from techseo_intelligence.storage.database import AuditDatabase


def create_app(db_path: str | None = None):
    if FastAPI is None:
        raise RuntimeError("FastAPI is not installed. Install requirements.txt to run the API server.")

    database_path = db_path or os.getenv("TECHSEO_DB_PATH", "techseo.duckdb")
    app = FastAPI(title="TechSEO Intelligence Hub", version="0.1.0")

    def db() -> AuditDatabase:
        return AuditDatabase(Path(database_path))

    @app.get("/")
    def root() -> dict[str, object]:
        return {
            "name": "TechSEO Intelligence Hub",
            "status": "ok",
            "endpoints": ["/health", "/summary", "/domains", "/issues?limit=500", "/docs"],
        }

    @app.get("/health")
    def health() -> dict[str, object]:
        database = db()
        try:
            return {"status": "ok", "database": database.summary()}
        finally:
            database.close()

    @app.get("/domains")
    def domains() -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  domain,
                  COUNT(*) AS url_count,
                  SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) AS http_errors,
                  AVG(response_time) AS avg_response_time
                FROM urls
                GROUP BY domain
                ORDER BY http_errors DESC, url_count DESC
                """
            )
        finally:
            database.close()

    @app.get("/issues")
    def issues(limit: int = 100) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                "SELECT * FROM findings ORDER BY CASE severity WHEN 'error' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, category, rule_id LIMIT ?",
                (limit,),
            )
        finally:
            database.close()

    @app.get("/summary")
    def summary() -> dict[str, object]:
        database = db()
        try:
            return {
                "database": database.summary(),
                "top_categories": database.fetch_all("SELECT category, COUNT(*) AS findings FROM findings GROUP BY category ORDER BY findings DESC"),
                "top_rules": database.fetch_all("SELECT rule_id, COUNT(*) AS findings FROM findings GROUP BY rule_id ORDER BY findings DESC LIMIT 20"),
            }
        finally:
            database.close()

    @app.get("/grafana/stats")
    def grafana_stats() -> list[dict[str, object]]:
        database = db()
        try:
            values = database.summary()
            return [
                {"metric": "URLs", "value": values["urls"]},
                {"metric": "Links", "value": values["links"]},
                {"metric": "Findings", "value": values["findings"]},
                {"metric": "Errors", "value": values["errors"]},
                {"metric": "Warnings", "value": values["warnings"]},
            ]
        finally:
            database.close()

    @app.get("/grafana/domain-health")
    def grafana_domain_health() -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  u.domain,
                  COUNT(DISTINCT u.url) AS url_count,
                  SUM(CASE WHEN u.status_code >= 400 THEN 1 ELSE 0 END) AS http_errors,
                  ROUND(AVG(u.response_time), 2) AS avg_response_time,
                  COUNT(f.rule_id) AS findings,
                  SUM(CASE WHEN f.severity = 'error' THEN 1 ELSE 0 END) AS errors,
                  SUM(CASE WHEN f.severity = 'warning' THEN 1 ELSE 0 END) AS warnings
                FROM urls u
                LEFT JOIN findings f ON f.url = u.url
                GROUP BY u.domain
                ORDER BY errors DESC, warnings DESC, url_count DESC
                """
            )
        finally:
            database.close()

    @app.get("/grafana/categories")
    def grafana_categories() -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  category,
                  COUNT(*) AS findings,
                  SUM(CASE WHEN severity = 'error' THEN 1 ELSE 0 END) AS errors,
                  SUM(CASE WHEN severity = 'warning' THEN 1 ELSE 0 END) AS warnings
                FROM findings
                GROUP BY category
                ORDER BY findings DESC
                """
            )
        finally:
            database.close()

    @app.get("/grafana/rules")
    def grafana_rules(limit: int = 20) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  rule_id,
                  category,
                  severity,
                  COUNT(*) AS findings
                FROM findings
                GROUP BY rule_id, category, severity
                ORDER BY findings DESC
                LIMIT ?
                """,
                (limit,),
            )
        finally:
            database.close()

    @app.get("/grafana/issues")
    def grafana_issues(limit: int = 500) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  severity,
                  category,
                  rule_id,
                  url,
                  title,
                  detail,
                  recommendation
                FROM findings
                ORDER BY CASE severity WHEN 'error' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, category, rule_id, url
                LIMIT ?
                """,
                (limit,),
            )
        finally:
            database.close()

    @app.get("/grafana/run-history")
    def grafana_run_history(limit: int = 30) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  created_at,
                  source_label,
                  urls,
                  links,
                  findings,
                  errors,
                  warnings,
                  ROUND(CASE WHEN findings = 0 THEN 0 ELSE (errors * 100.0 / findings) END, 2) AS error_rate
                FROM audit_runs
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            )
        finally:
            database.close()

    @app.get("/grafana/latest-delta")
    def grafana_latest_delta() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT created_at, urls, links, findings, errors, warnings
                FROM audit_runs
                ORDER BY created_at DESC
                LIMIT 2
                """
            )
            if not rows:
                return []
            latest = rows[0]
            previous = rows[1] if len(rows) > 1 else {}
            metrics = ["urls", "links", "findings", "errors", "warnings"]
            return [
                {
                    "metric": metric,
                    "latest": latest.get(metric, 0),
                    "previous": previous.get(metric, 0),
                    "delta": latest.get(metric, 0) - previous.get(metric, 0) if previous else 0,
                    "created_at": latest.get("created_at"),
                }
                for metric in metrics
            ]
        finally:
            database.close()

    @app.get("/grafana/domain-trends")
    def grafana_domain_trends(limit: int = 100) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  created_at,
                  domain,
                  url_count,
                  issue_count,
                  error_count,
                  warning_count,
                  health_score
                FROM run_domain_metrics
                ORDER BY created_at DESC, error_count DESC, warning_count DESC
                LIMIT ?
                """,
                (limit,),
            )
        finally:
            database.close()

    @app.get("/grafana/watchlist")
    def grafana_watchlist() -> list[dict[str, object]]:
        database = db()
        try:
            latest = database.fetch_all("SELECT run_id FROM audit_runs ORDER BY created_at DESC LIMIT 1")
            if not latest:
                return []
            run_id = latest[0]["run_id"]
            return database.fetch_all(
                """
                SELECT
                  severity,
                  category,
                  rule_id,
                  COUNT(*) AS findings
                FROM findings
                WHERE severity = 'error'
                   OR rule_id IN ('noindex', 'status_error', 'broken_internal_link', 'missing_hreflang_self_reference', 'slow_response')
                GROUP BY severity, category, rule_id
                ORDER BY CASE severity WHEN 'error' THEN 0 ELSE 1 END, findings DESC
                LIMIT 25
                """,
                (),
            )
        finally:
            database.close()

    @app.get("/grafana/indexation/summary")
    def grafana_indexation_summary() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  COUNT(*) AS total_urls,
                  SUM(CASE WHEN status_code BETWEEN 200 AND 299 THEN 1 ELSE 0 END) AS urls_2xx,
                  SUM(CASE WHEN status_code BETWEEN 300 AND 399 THEN 1 ELSE 0 END) AS urls_3xx,
                  SUM(CASE WHEN status_code BETWEEN 400 AND 499 THEN 1 ELSE 0 END) AS urls_4xx,
                  SUM(CASE WHEN status_code >= 500 THEN 1 ELSE 0 END) AS urls_5xx,
                  SUM(CASE WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 1 ELSE 0 END) AS indexed_pages,
                  SUM(CASE WHEN status_code NOT BETWEEN 200 AND 299 OR LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 1 ELSE 0 END) AS non_indexed_pages
                FROM urls
                """
            )
            row = rows[0] if rows else {}
            total = row.get("total_urls", 0) or 1
            metrics = [
                ("200 URLs", row.get("urls_2xx", 0)),
                ("3xx URLs", row.get("urls_3xx", 0)),
                ("4xx URLs", row.get("urls_4xx", 0)),
                ("5xx URLs", row.get("urls_5xx", 0)),
                ("Indexed pages", row.get("indexed_pages", 0)),
                ("Non-indexed pages", row.get("non_indexed_pages", 0)),
            ]
            return [{"metric": label, "value": value or 0, "percent": round((value or 0) * 100 / total, 2)} for label, value in metrics]
        finally:
            database.close()

    @app.get("/grafana/indexation/verdict")
    def grafana_indexation_verdict() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 'PASS'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'NEUTRAL'
                    ELSE 'FAIL'
                  END AS label,
                  COUNT(*) AS value
                FROM urls
                GROUP BY label
                ORDER BY value DESC
                """
            )
            return _with_percent(rows)
        finally:
            database.close()

    @app.get("/grafana/indexation/robots")
    def grafana_indexation_robots() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  CASE
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'NOINDEX'
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%nofollow%' THEN 'NOFOLLOW'
                    ELSE 'ALLOWED'
                  END AS label,
                  COUNT(*) AS value
                FROM urls
                GROUP BY label
                ORDER BY value DESC
                """
            )
            return _with_percent(rows)
        finally:
            database.close()

    @app.get("/grafana/indexation/fetch-state")
    def grafana_indexation_fetch_state() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 THEN 'SUCCESSFUL'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'REDIRECT'
                    WHEN status_code = 404 THEN 'NOT_FOUND'
                    WHEN status_code = 403 THEN 'ACCESS_DENIED'
                    WHEN status_code >= 500 THEN 'SERVER_ERROR'
                    WHEN status_code IS NULL THEN 'UNKNOWN'
                    ELSE 'OTHER'
                  END AS label,
                  COUNT(*) AS value
                FROM urls
                GROUP BY label
                ORDER BY value DESC
                """
            )
            return _with_percent(rows)
        finally:
            database.close()

    @app.get("/grafana/indexation/coverage")
    def grafana_indexation_coverage() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 'Submitted and indexed'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'Page with redirect'
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'Excluded by noindex'
                    ELSE 'URL is unknown to Google'
                  END AS label,
                  COUNT(*) AS value
                FROM urls
                GROUP BY label
                ORDER BY value DESC
                """
            )
            return _with_percent(rows)
        finally:
            database.close()

    @app.get("/grafana/indexation/indexing-state")
    def grafana_indexation_indexing_state() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  CASE
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'BLOCKED_BY_META_TAG'
                    WHEN status_code BETWEEN 200 AND 299 THEN 'INDEXING_ALLOWED'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'INDEXING_STATE_UNSPECIFIED'
                    ELSE 'NOT_INDEXABLE'
                  END AS label,
                  COUNT(*) AS value
                FROM urls
                GROUP BY label
                ORDER BY value DESC
                """
            )
            return _with_percent(rows)
        finally:
            database.close()

    @app.get("/grafana/indexation/pages")
    def grafana_indexation_pages(limit: int = 500) -> list[dict[str, object]]:
        database = db()
        try:
            return database.fetch_all(
                """
                SELECT
                  url,
                  status_code,
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 'PASS'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'NEUTRAL'
                    ELSE 'FAIL'
                  END AS index_status_verdict,
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 THEN 'SUCCESSFUL'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'REDIRECT'
                    WHEN status_code = 404 THEN 'NOT_FOUND'
                    WHEN status_code = 403 THEN 'ACCESS_DENIED'
                    WHEN status_code >= 500 THEN 'SERVER_ERROR'
                    ELSE 'OTHER'
                  END AS page_fetch_state,
                  CASE
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'NOINDEX'
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%nofollow%' THEN 'NOFOLLOW'
                    ELSE 'ALLOWED'
                  END AS robots_txt_state,
                  CASE
                    WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 'Submitted and indexed'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'Page with redirect'
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'Excluded by noindex'
                    ELSE 'URL is unknown to Google'
                  END AS coverage_state,
                  CASE
                    WHEN LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 'BLOCKED_BY_META_TAG'
                    WHEN status_code BETWEEN 200 AND 299 THEN 'INDEXING_ALLOWED'
                    WHEN status_code BETWEEN 300 AND 399 THEN 'INDEXING_STATE_UNSPECIFIED'
                    ELSE 'NOT_INDEXABLE'
                  END AS indexing_state,
                  canonical_url,
                  title
                FROM urls
                ORDER BY CASE WHEN status_code BETWEEN 200 AND 299 THEN 1 ELSE 0 END, status_code DESC, url
                LIMIT ?
                """,
                (limit,),
            )
        finally:
            database.close()

    @app.get("/grafana/command/gauges")
    def grafana_command_gauges() -> list[dict[str, object]]:
        database = db()
        try:
            rows = database.fetch_all(
                """
                SELECT
                  COUNT(*) AS total_urls,
                  SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) AS http_errors,
                  SUM(CASE WHEN status_code BETWEEN 200 AND 299 AND LOWER(COALESCE(robots, '')) NOT LIKE '%noindex%' THEN 1 ELSE 0 END) AS indexable,
                  SUM(CASE WHEN status_code NOT BETWEEN 200 AND 299 OR LOWER(COALESCE(robots, '')) LIKE '%noindex%' THEN 1 ELSE 0 END) AS non_indexable
                FROM urls
                """
            )
            totals = rows[0] if rows else {}
            total_urls = totals.get("total_urls", 0) or 1
            domain_scores = database.fetch_all(
                """
                SELECT AVG(health_score) AS health_score
                FROM run_domain_metrics
                WHERE run_id = (SELECT run_id FROM audit_runs ORDER BY created_at DESC LIMIT 1)
                """
            )
            health_score = domain_scores[0].get("health_score") if domain_scores else None
            if health_score is None:
                health_score = max(0, 100 - ((totals.get("http_errors", 0) or 0) * 100 / total_urls))
            return [
                {"metric": "Health Score", "value": round(float(health_score), 2), "unit": "percent"},
                {"metric": "Indexable Rate", "value": round((totals.get("indexable", 0) or 0) * 100 / total_urls, 2), "unit": "percent"},
                {"metric": "HTTP Error Rate", "value": round((totals.get("http_errors", 0) or 0) * 100 / total_urls, 2), "unit": "percent"},
                {"metric": "Non-indexed Rate", "value": round((totals.get("non_indexable", 0) or 0) * 100 / total_urls, 2), "unit": "percent"},
            ]
        finally:
            database.close()

    return app


def _with_percent(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    total = sum((row.get("value", 0) or 0) for row in rows) or 1
    return [{**row, "percent": round((row.get("value", 0) or 0) * 100 / total, 2)} for row in rows]


app = create_app() if FastAPI is not None else None
