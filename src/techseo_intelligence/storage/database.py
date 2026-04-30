from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from techseo_intelligence.models.contracts import Finding, PluginPayload

try:
    import duckdb  # type: ignore
except ImportError:  # pragma: no cover - exercised in dependency-light environments
    duckdb = None


class AuditDatabase:
    def __init__(self, path: str | Path = "techseo.duckdb") -> None:
        self.path = str(path)
        self.engine = "duckdb" if duckdb else "sqlite"
        self.connection = duckdb.connect(self.path) if duckdb else sqlite3.connect(self.path)
        if not duckdb:
            self.connection.row_factory = sqlite3.Row
        self.create_schema()

    def create_schema(self) -> None:
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS urls (
                url TEXT PRIMARY KEY,
                domain TEXT,
                status_code INTEGER,
                title TEXT,
                meta_description TEXT,
                h1 TEXT,
                canonical_url TEXT,
                robots TEXT,
                lang TEXT,
                response_time DOUBLE,
                size INTEGER,
                word_count INTEGER,
                internal_links INTEGER,
                external_links INTEGER,
                depth INTEGER,
                raw_json TEXT
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                source_url TEXT,
                target_url TEXT,
                target_domain TEXT,
                target_status INTEGER,
                is_internal BOOLEAN,
                placement TEXT,
                anchor_text TEXT,
                raw_json TEXT
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS findings (
                rule_id TEXT,
                url TEXT,
                severity TEXT,
                category TEXT,
                title TEXT,
                detail TEXT,
                recommendation TEXT,
                evidence_json TEXT
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS domain_registry (
                name TEXT,
                url TEXT,
                domain TEXT,
                match TEXT
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_runs (
                run_id TEXT PRIMARY KEY,
                created_at TEXT,
                source_label TEXT,
                urls INTEGER,
                links INTEGER,
                findings INTEGER,
                errors INTEGER,
                warnings INTEGER,
                summary_json TEXT
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS run_domain_metrics (
                run_id TEXT,
                created_at TEXT,
                domain TEXT,
                url_count INTEGER,
                issue_count INTEGER,
                error_count INTEGER,
                warning_count INTEGER,
                health_score INTEGER
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS run_category_metrics (
                run_id TEXT,
                created_at TEXT,
                category TEXT,
                findings INTEGER
            )
            """
        )
        self.execute(
            """
            CREATE TABLE IF NOT EXISTS run_rule_metrics (
                run_id TEXT,
                created_at TEXT,
                rule_id TEXT,
                findings INTEGER
            )
            """
        )

    def replace_payload(self, payload: PluginPayload) -> None:
        self.execute("DELETE FROM urls")
        self.execute("DELETE FROM links")
        self.execute("DELETE FROM domain_registry")

        for page in payload.get("urls", []):
            self.execute(
                "INSERT OR REPLACE INTO urls VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    page.get("url"),
                    page.get("domain"),
                    page.get("status_code"),
                    page.get("title"),
                    page.get("meta_description"),
                    page.get("h1"),
                    page.get("canonical_url"),
                    page.get("robots"),
                    page.get("lang"),
                    page.get("response_time"),
                    page.get("size"),
                    page.get("word_count"),
                    page.get("internal_links"),
                    page.get("external_links"),
                    page.get("depth"),
                    json.dumps(page, ensure_ascii=False),
                ),
            )

        for link in payload.get("links", []):
            self.execute(
                "INSERT INTO links VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    link.get("source_url"),
                    link.get("target_url"),
                    link.get("target_domain"),
                    link.get("target_status"),
                    link.get("is_internal"),
                    link.get("placement"),
                    link.get("anchor_text"),
                    json.dumps(link, ensure_ascii=False),
                ),
            )

        for item in payload.get("domain_registry", []):
            self.execute(
                "INSERT INTO domain_registry VALUES (?, ?, ?, ?)",
                (item.get("name"), item.get("url"), item.get("domain"), item.get("match")),
            )
        self.commit()

    def replace_findings(self, findings: list[Finding]) -> None:
        self.execute("DELETE FROM findings")
        for finding in findings:
            self.execute(
                "INSERT INTO findings VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    finding.rule_id,
                    finding.url,
                    finding.severity,
                    finding.category,
                    finding.title,
                    finding.detail,
                    finding.recommendation,
                    json.dumps(finding.evidence, ensure_ascii=False),
                ),
            )
        self.commit()

    def add_run_snapshot(self, summary: dict[str, Any], source_label: str = "manual") -> str:
        created_at = datetime.now(UTC).replace(microsecond=0).isoformat()
        run_id = f"run-{created_at}"
        totals = summary.get("totals", {})
        self.execute(
            "INSERT OR REPLACE INTO audit_runs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                run_id,
                created_at,
                source_label,
                totals.get("urls", 0),
                totals.get("links", 0),
                totals.get("findings", 0),
                totals.get("errors", 0),
                totals.get("warnings", 0),
                json.dumps(summary, ensure_ascii=False),
            ),
        )
        for domain in summary.get("domains", []):
            self.execute(
                "INSERT INTO run_domain_metrics VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    created_at,
                    domain.get("domain"),
                    domain.get("url_count", 0),
                    domain.get("issue_count", 0),
                    domain.get("error_count", 0),
                    domain.get("warning_count", 0),
                    domain.get("health_score", 0),
                ),
            )
        for category, count in summary.get("categories", []):
            self.execute("INSERT INTO run_category_metrics VALUES (?, ?, ?, ?)", (run_id, created_at, category, count))
        for rule_id, count in summary.get("top_rules", []):
            self.execute("INSERT INTO run_rule_metrics VALUES (?, ?, ?, ?)", (run_id, created_at, rule_id, count))
        self.commit()
        return run_id

    def summary(self) -> dict[str, Any]:
        return {
            "engine": self.engine,
            "urls": self.scalar("SELECT COUNT(*) FROM urls"),
            "links": self.scalar("SELECT COUNT(*) FROM links"),
            "findings": self.scalar("SELECT COUNT(*) FROM findings"),
            "errors": self.scalar("SELECT COUNT(*) FROM findings WHERE severity = 'error'"),
            "warnings": self.scalar("SELECT COUNT(*) FROM findings WHERE severity = 'warning'"),
        }

    def fetch_all(self, query: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        cursor = self.connection.execute(query, params)
        columns = [item[0] for item in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]

    def scalar(self, query: str, params: tuple[Any, ...] = ()) -> Any:
        row = self.connection.execute(query, params).fetchone()
        return row[0] if row else None

    def execute(self, query: str, params: tuple[Any, ...] = ()) -> None:
        self.connection.execute(query, params)

    def commit(self) -> None:
        if hasattr(self.connection, "commit"):
            self.connection.commit()

    def close(self) -> None:
        self.connection.close()


def finding_to_dict(finding: Finding) -> dict[str, Any]:
    return asdict(finding)
