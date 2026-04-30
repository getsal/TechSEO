from __future__ import annotations

from pathlib import Path

from techseo_intelligence.adapters.librecrawl import (
    load_domain_registry,
    load_export_csv,
    load_issues_csv,
    load_librecrawl_json,
    merge_payloads,
)
from techseo_intelligence.models.contracts import PluginPayload


def build_payload(
    exports: list[str] | None = None,
    json_files: list[str] | None = None,
    issue_files: list[str] | None = None,
    domains_file: str | None = None,
) -> PluginPayload:
    payloads = []
    for path in exports or []:
        payloads.append(load_export_csv(Path(path)))
    for path in json_files or []:
        payloads.append(load_librecrawl_json(Path(path)))

    imported_issues = []
    for path in issue_files or []:
        imported_issues.extend(load_issues_csv(Path(path)))

    return merge_payloads(payloads, imported_issues, load_domain_registry(domains_file))
