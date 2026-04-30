from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from techseo_intelligence.ingest.pipeline import build_payload
from techseo_intelligence.reports.exporters import (
    llm_brief,
    plugin_compatible_output,
    write_findings_csv,
    write_json,
)
from techseo_intelligence.rules.engine import evaluate, load_rule_config, summarize
from techseo_intelligence.storage.database import AuditDatabase


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="techseo", description="TechSEO Intelligence Hub CLI")
    parser.add_argument("--db", default="techseo.duckdb", help="DuckDB path. Falls back to SQLite if duckdb is not installed.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    import_parser = subparsers.add_parser("import", help="Import LibreCrawl data into the local database.")
    add_input_args(import_parser)
    add_db_arg(import_parser)

    analyze_parser = subparsers.add_parser("analyze", help="Run audit rules and persist findings.")
    add_input_args(analyze_parser)
    add_db_arg(analyze_parser)
    analyze_parser.add_argument("--rules", default="configs/rules.json")
    analyze_parser.add_argument("--source-label", default="manual")

    export_parser = subparsers.add_parser("export", help="Export findings, summaries, and plugin-compatible JSON.")
    add_input_args(export_parser)
    export_parser.add_argument("--rules", default="configs/rules.json")
    export_parser.add_argument("--out-dir", default="reports")

    serve_parser = subparsers.add_parser("serve", help="Run the FastAPI service.")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", default=8000, type=int)

    args = parser.parse_args(argv)

    if args.command == "import":
        payload = payload_from_args(args)
        database = AuditDatabase(args.db)
        try:
            database.replace_payload(payload)
            print(json.dumps(database.summary(), indent=2))
        finally:
            database.close()
    elif args.command == "analyze":
        payload = payload_from_args(args)
        config = load_rule_config(args.rules)
        findings = sort_findings(evaluate(payload, config))
        summary = summarize(payload, findings, config)
        database = AuditDatabase(args.db)
        try:
            database.replace_payload(payload)
            database.replace_findings(findings)
            database.add_run_snapshot(summary, args.source_label)
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        finally:
            database.close()
    elif args.command == "export":
        payload = payload_from_args(args)
        config = load_rule_config(args.rules)
        findings = sort_findings(evaluate(payload, config))
        summary = summarize(payload, findings, config)
        out_dir = Path(args.out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        write_json(out_dir / "summary.json", summary)
        write_json(out_dir / "findings.json", [asdict(item) for item in findings])
        write_findings_csv(out_dir / "findings.csv", findings)
        write_json(out_dir / "plugin-compatible-output.json", plugin_compatible_output(payload, findings, summary))
        (out_dir / "llm-brief.md").write_text(llm_brief(summary, findings), encoding="utf-8")
        print(f"Wrote reports to {out_dir}")
    elif args.command == "serve":
        from techseo_intelligence.api.app import FastAPI

        if FastAPI is None:
            raise SystemExit("FastAPI is not installed. Run `pip install -r requirements.txt` before serving the API.")
        import uvicorn

        uvicorn.run("techseo_intelligence.api.app:app", host=args.host, port=args.port, reload=False)


def add_input_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--export", action="append", default=[], help="LibreCrawl export CSV. Can be passed multiple times.")
    parser.add_argument("--json", action="append", default=[], help="LibreCrawl full JSON. Can be passed multiple times.")
    parser.add_argument("--issues", action="append", default=[], help="LibreCrawl issues CSV. Can be passed multiple times.")
    parser.add_argument("--domains", default=None, help="Domain registry TSV, e.g. igaming_url_list.tsv.")


def add_db_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--db", default="techseo.duckdb", help="DuckDB path. Falls back to SQLite if duckdb is not installed.")


def payload_from_args(args: Any) -> dict[str, Any]:
    if not (args.export or args.json):
        raise SystemExit("Pass at least one --export CSV or --json LibreCrawl file.")
    return build_payload(args.export, args.json, args.issues, args.domains)


def sort_findings(findings):
    severity_rank = {"error": 0, "warning": 1, "info": 2}
    return sorted(findings, key=lambda item: (severity_rank.get(item.severity, 9), item.category, item.rule_id, item.url))


if __name__ == "__main__":
    main()
