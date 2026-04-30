from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from techseo_intelligence.models.contracts import Finding, PluginPayload


DEFAULT_RULES_PATH = Path("configs/rules.json")


def load_rule_config(path: str | Path | None = None) -> dict[str, Any]:
    rule_path = Path(path or DEFAULT_RULES_PATH)
    with rule_path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def evaluate(payload: PluginPayload, config: dict[str, Any] | None = None) -> list[Finding]:
    config = config or load_rule_config()
    enabled = config.get("rules", {})
    thresholds = config.get("thresholds", {})
    urls = payload.get("urls", [])
    links = payload.get("links", [])
    findings: list[Finding] = []

    title_counts = _field_counts(urls, "title")
    meta_counts = _field_counts(urls, "meta_description")
    h1_counts = _field_counts(urls, "h1")
    incoming_counts = Counter(link.get("target_url") for link in links if link.get("is_internal"))

    for page in urls:
        url = page.get("url", "")
        status = page.get("status_code")
        robots = (page.get("robots") or "").lower()
        canonical = page.get("canonical_url") or ""

        if enabled.get("status_error") and status and status >= 400:
            findings.append(_finding("status_error", page, "error", "Crawlability", "HTTP error status", f"Status code is {status}.", "Fix the URL, redirect target, or server response.", {"status_code": status}))

        if enabled.get("missing_canonical") and status == 200 and not canonical:
            findings.append(_finding("missing_canonical", page, "warning", "Indexability", "Missing canonical URL", "The page does not declare a canonical URL.", "Add a self-referencing canonical or the intended canonical target."))

        if enabled.get("canonical_different") and canonical and canonical.rstrip("/") != url.rstrip("/"):
            findings.append(_finding("canonical_different", page, "warning", "Indexability", "Canonical points elsewhere", f"Canonical target is {canonical}.", "Verify whether the page should be indexable or consolidated.", {"canonical_url": canonical}))

        if enabled.get("noindex") and "noindex" in robots:
            findings.append(_finding("noindex", page, "error", "Indexability", "Noindex present", "The robots directive includes noindex.", "Remove noindex from pages that should rank.", {"robots": page.get("robots")}))

        if enabled.get("nofollow") and "nofollow" in robots:
            findings.append(_finding("nofollow", page, "warning", "Crawlability", "Nofollow present", "The robots directive includes nofollow.", "Confirm whether link discovery should be blocked.", {"robots": page.get("robots")}))

        if enabled.get("missing_title") and status == 200 and not page.get("title"):
            findings.append(_finding("missing_title", page, "error", "Content", "Missing title", "The page has no title tag.", "Add a descriptive unique title."))

        if enabled.get("duplicate_title") and _has_duplicate(page, "title", title_counts):
            findings.append(_finding("duplicate_title", page, "warning", "Duplication", "Duplicate title", "The title is shared by multiple URLs.", "Make the title unique or consolidate duplicate pages.", {"duplicates": title_counts[page["title"].strip()]}))

        if enabled.get("duplicate_meta_description") and _has_duplicate(page, "meta_description", meta_counts):
            findings.append(_finding("duplicate_meta_description", page, "warning", "Duplication", "Duplicate meta description", "The meta description is shared by multiple URLs.", "Make the description unique or remove unnecessary duplicate pages.", {"duplicates": meta_counts[page["meta_description"].strip()]}))

        if enabled.get("duplicate_h1") and _has_duplicate(page, "h1", h1_counts):
            findings.append(_finding("duplicate_h1", page, "warning", "Duplication", "Duplicate H1", "The H1 is shared by multiple URLs.", "Use page-specific H1s where pages target different intents.", {"duplicates": h1_counts[page["h1"].strip()]}))

        word_count = page.get("word_count")
        if enabled.get("thin_content") and word_count is not None and word_count < thresholds.get("thin_content_words", 250):
            findings.append(_finding("thin_content", page, "warning", "Content", "Thin content candidate", f"Word count is {word_count}.", "Review whether the page answers its target intent.", {"word_count": word_count}))

        if enabled.get("missing_hreflang_self_reference") and page.get("hreflang") and not _hreflang_self_references(page):
            findings.append(_finding("missing_hreflang_self_reference", page, "error", "International SEO", "Missing hreflang self-reference", "The hreflang group does not appear to include the current URL.", "Add a self-referencing hreflang entry and verify return tags.", {"hreflang": page.get("hreflang")}))

        if enabled.get("missing_structured_data") and status == 200 and not _has_structured_data(page):
            findings.append(_finding("missing_structured_data", page, "warning", "Structured Data", "Missing structured data", "No JSON-LD/schema.org markup was detected.", "Add schema.org markup appropriate to the page type."))

        response_time = page.get("response_time")
        if enabled.get("slow_response") and response_time and response_time > thresholds.get("slow_response_ms", 2000):
            findings.append(_finding("slow_response", page, "warning", "Performance", "Slow response time", f"Response time is {response_time:.0f} ms.", "Investigate server, CDN, caching, and rendering bottlenecks.", {"response_time": response_time}))

        size = page.get("size")
        if enabled.get("large_page") and size and size > thresholds.get("large_page_bytes", 1000000):
            findings.append(_finding("large_page", page, "warning", "Performance", "Large page size", f"Page size is {size} bytes.", "Review HTML weight, inlined assets, and template bloat.", {"size": size}))

        if enabled.get("orphan_candidate") and status == 200 and page.get("depth") not in (0, None) and incoming_counts[url] == 0:
            findings.append(_finding("orphan_candidate", page, "warning", "Architecture", "Orphan candidate", "No internal incoming links were found in the crawl link graph.", "Add crawlable internal links from relevant hub pages.", {"incoming_links": 0}))

    if enabled.get("broken_internal_link"):
        for link in links:
            status = link.get("target_status")
            if link.get("is_internal") and status and status >= 400:
                findings.append(
                    Finding(
                        rule_id="broken_internal_link",
                        url=link.get("source_url", ""),
                        severity="error",
                        category="Architecture",
                        title="Broken internal link",
                        detail=f"Internal link points to {link.get('target_url')} with status {status}.",
                        recommendation="Update, remove, or redirect the broken target.",
                        evidence={"target_url": link.get("target_url"), "target_status": status, "anchor_text": link.get("anchor_text"), "placement": link.get("placement")},
                    )
                )

    return findings


def summarize(payload: PluginPayload, findings: list[Finding], config: dict[str, Any] | None = None) -> dict[str, Any]:
    config = config or load_rule_config()
    weights = config.get("weights", {"error": 8, "warning": 3, "info": 1})
    by_domain: dict[str, dict[str, Any]] = defaultdict(lambda: {"url_count": 0, "issue_count": 0, "error_count": 0, "warning_count": 0, "health_score": 100})
    url_domains = {page["url"]: page.get("domain", "") for page in payload.get("urls", []) if page.get("url")}

    for page in payload.get("urls", []):
        by_domain[page.get("domain", "")]["url_count"] += 1

    for finding in findings:
        domain = url_domains.get(finding.url) or _domain_from_any_url(finding.url)
        entry = by_domain[domain]
        entry["issue_count"] += 1
        if finding.severity == "error":
            entry["error_count"] += 1
        elif finding.severity == "warning":
            entry["warning_count"] += 1

    domains = []
    for domain, values in sorted(by_domain.items()):
        penalty = values["error_count"] * weights.get("error", 8) + values["warning_count"] * weights.get("warning", 3)
        denominator = max(values["url_count"], 1)
        values["health_score"] = max(0, min(100, round(100 - penalty / denominator)))
        domains.append({"domain": domain, **values})

    return {
        "totals": {
            "urls": len(payload.get("urls", [])),
            "links": len(payload.get("links", [])),
            "findings": len(findings),
            "errors": sum(1 for item in findings if item.severity == "error"),
            "warnings": sum(1 for item in findings if item.severity == "warning"),
        },
        "domains": domains,
        "categories": Counter(item.category for item in findings).most_common(),
        "top_rules": Counter(item.rule_id for item in findings).most_common(20),
    }


def _field_counts(urls: list[dict[str, Any]], field: str) -> Counter[str]:
    return Counter(str(page.get(field, "")).strip() for page in urls if str(page.get(field, "")).strip())


def _has_duplicate(page: dict[str, Any], field: str, counts: Counter[str]) -> bool:
    value = str(page.get(field, "")).strip()
    return bool(value and counts[value] > 1)


def _has_structured_data(page: dict[str, Any]) -> bool:
    json_ld = page.get("json_ld")
    schema_org = page.get("schema_org")
    if isinstance(json_ld, str):
        return bool(json_ld.strip() and not json_ld.strip().startswith("0"))
    return bool(json_ld or schema_org)


def _hreflang_self_references(page: dict[str, Any]) -> bool:
    current = str(page.get("url", "")).rstrip("/")
    for item in page.get("hreflang", []):
        if isinstance(item, dict):
            target = item.get("href") or item.get("url") or item.get("link")
        else:
            target = str(item)
        if target and str(target).rstrip("/") == current:
            return True
    return False


def _finding(rule_id: str, page: dict[str, Any], severity: str, category: str, title: str, detail: str, recommendation: str, evidence: dict[str, Any] | None = None) -> Finding:
    return Finding(rule_id, page.get("url", ""), severity, category, title, detail, recommendation, evidence or {})


def _domain_from_any_url(url: str) -> str:
    from urllib.parse import urlparse

    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host
