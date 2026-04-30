from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from techseo_intelligence.models.contracts import PluginPayload


def domain_from_url(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def parse_count(value: Any) -> int:
    if isinstance(value, int):
        return value
    if not value:
        return 0
    text = str(value).strip()
    number = text.split(" ", 1)[0].replace(",", "")
    try:
        return int(number)
    except ValueError:
        return 0


def parse_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_domain_registry(path: str | Path | None) -> list[dict[str, str]]:
    if not path:
        return []
    registry_path = Path(path)
    if not registry_path.exists():
        return []
    with registry_path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def load_librecrawl_json(path: str | Path) -> PluginPayload:
    with Path(path).open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return normalize_payload(data)


def load_export_csv(path: str | Path) -> PluginPayload:
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    urls: list[dict[str, Any]] = []
    for row in rows:
        urls.append(
            {
                "url": row.get("url", ""),
                "domain": domain_from_url(row.get("url", "")),
                "status_code": int(row["status_code"]) if row.get("status_code", "").isdigit() else None,
                "title": row.get("title") or "",
                "meta_description": row.get("meta_description") or "",
                "h1": row.get("h1") or "",
                "content_type": row.get("content_type") or "",
                "response_time": parse_float(row.get("response_time")),
                "canonical_url": row.get("canonical_url") or "",
                "json_ld": row.get("json_ld") or "",
                "schema_org": [],
                "analytics": row.get("analytics") or "",
                "internal_links": parse_count(row.get("internal_links")),
                "external_links": parse_count(row.get("external_links")),
                "lang": row.get("lang") or "",
                "robots": row.get("robots") or "",
                "hreflang": [],
                "images": [],
                "word_count": None,
                "size": None,
                "depth": None,
                "linked_from": [],
            }
        )
    return normalize_payload({"urls": urls, "links": [], "issues": [], "stats": {"crawled": len(urls)}})


def load_issues_csv(path: str | Path) -> list[dict[str, Any]]:
    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def merge_payloads(
    payloads: list[PluginPayload],
    imported_issues: list[dict[str, Any]] | None = None,
    domain_registry: list[dict[str, str]] | None = None,
) -> PluginPayload:
    urls: dict[str, dict[str, Any]] = {}
    links: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    stats: dict[str, Any] = {}

    for payload in payloads:
        for item in payload.get("urls", []):
            if item.get("url"):
                urls[item["url"]] = item
        links.extend(payload.get("links", []))
        issues.extend(payload.get("issues", []))
        stats.update(payload.get("stats", {}))

    if imported_issues:
        issues.extend(imported_issues)

    normalized = normalize_payload({"urls": list(urls.values()), "links": links, "issues": issues, "stats": stats})
    normalized["domain_registry"] = domain_registry or []
    return normalized


def normalize_payload(data: dict[str, Any]) -> PluginPayload:
    urls = [_normalize_url(item) for item in data.get("urls", [])]
    links = [_normalize_link(item) for item in data.get("links", [])]
    issues = [_normalize_issue(item) for item in data.get("issues", [])]
    return {
        "urls": urls,
        "links": links,
        "issues": issues,
        "stats": data.get("stats", {}) or {},
        "baseUrl": data.get("baseUrl", ""),
        "timestamp": data.get("timestamp", ""),
        "version": data.get("version", ""),
    }


def _normalize_url(item: dict[str, Any]) -> dict[str, Any]:
    url = item.get("url", "")
    return {
        **item,
        "url": url,
        "domain": item.get("domain") or domain_from_url(url),
        "status_code": _safe_int(item.get("status_code")),
        "title": item.get("title") or "",
        "meta_description": item.get("meta_description") or "",
        "h1": item.get("h1") or "",
        "canonical_url": item.get("canonical_url") or "",
        "robots": item.get("robots") or "",
        "lang": item.get("lang") or "",
        "response_time": parse_float(item.get("response_time")),
        "size": _safe_int(item.get("size")),
        "word_count": _safe_int(item.get("word_count")),
        "internal_links": parse_count(item.get("internal_links")),
        "external_links": parse_count(item.get("external_links")),
        "hreflang": item.get("hreflang") or [],
        "schema_org": item.get("schema_org") or [],
        "json_ld": item.get("json_ld") or "",
        "linked_from": item.get("linked_from") or [],
    }


def _normalize_link(item: dict[str, Any]) -> dict[str, Any]:
    return {
        **item,
        "source_url": item.get("source_url", ""),
        "target_url": item.get("target_url", ""),
        "target_domain": item.get("target_domain") or domain_from_url(item.get("target_url", "")),
        "target_status": _safe_int(item.get("target_status")),
        "is_internal": bool(item.get("is_internal")),
        "placement": item.get("placement") or "",
        "anchor_text": item.get("anchor_text") or "",
    }


def _normalize_issue(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "url": item.get("url", ""),
        "type": item.get("type", "warning"),
        "category": item.get("category", "LibreCrawl"),
        "issue": item.get("issue", ""),
        "details": item.get("details", ""),
    }


def _safe_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
