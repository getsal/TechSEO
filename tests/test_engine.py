from __future__ import annotations

import unittest

from techseo_intelligence.adapters.librecrawl import normalize_payload
from techseo_intelligence.rules.engine import evaluate, summarize


class EngineTest(unittest.TestCase):
    def test_core_findings_and_plugin_contract_shape(self) -> None:
        payload = normalize_payload(
            {
                "urls": [
                    {
                        "url": "https://example.com/a",
                        "status_code": 200,
                        "title": "Same",
                        "meta_description": "Same description",
                        "h1": "Same H1",
                        "canonical_url": "",
                        "robots": "noindex,nofollow",
                        "lang": "en",
                        "json_ld": "",
                        "word_count": 120,
                        "response_time": 2500,
                        "depth": 1,
                    },
                    {
                        "url": "https://example.com/b",
                        "status_code": 200,
                        "title": "Same",
                        "meta_description": "Same description",
                        "h1": "Same H1",
                        "canonical_url": "https://example.com/c",
                        "robots": "",
                        "lang": "en",
                        "json_ld": "1 scripts",
                        "hreflang": [{"hreflang": "en", "href": "https://example.com/other"}],
                        "depth": 1,
                    },
                    {
                        "url": "https://example.com/missing",
                        "status_code": 404,
                        "title": "",
                    },
                ],
                "links": [
                    {
                        "source_url": "https://example.com/a",
                        "target_url": "https://example.com/missing",
                        "target_status": 404,
                        "is_internal": True,
                        "placement": "body",
                        "anchor_text": "Broken",
                    }
                ],
                "issues": [],
                "stats": {"crawled": 3},
            }
        )

        self.assertEqual(set(payload.keys()), {"urls", "links", "issues", "stats", "baseUrl", "timestamp", "version"})
        findings = evaluate(payload)
        rule_ids = {item.rule_id for item in findings}

        self.assertIn("missing_canonical", rule_ids)
        self.assertIn("canonical_different", rule_ids)
        self.assertIn("noindex", rule_ids)
        self.assertIn("nofollow", rule_ids)
        self.assertIn("duplicate_title", rule_ids)
        self.assertIn("duplicate_meta_description", rule_ids)
        self.assertIn("duplicate_h1", rule_ids)
        self.assertIn("thin_content", rule_ids)
        self.assertIn("missing_hreflang_self_reference", rule_ids)
        self.assertIn("missing_structured_data", rule_ids)
        self.assertIn("slow_response", rule_ids)
        self.assertIn("status_error", rule_ids)
        self.assertIn("broken_internal_link", rule_ids)

        summary = summarize(payload, findings)
        self.assertEqual(summary["totals"]["urls"], 3)
        self.assertGreater(summary["totals"]["errors"], 0)


if __name__ == "__main__":
    unittest.main()
