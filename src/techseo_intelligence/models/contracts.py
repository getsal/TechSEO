from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


PluginPayload = dict[str, Any]


@dataclass(frozen=True)
class Finding:
    rule_id: str
    url: str
    severity: str
    category: str
    title: str
    detail: str
    recommendation: str
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class DomainSummary:
    domain: str
    url_count: int
    issue_count: int
    error_count: int
    warning_count: int
    health_score: int
