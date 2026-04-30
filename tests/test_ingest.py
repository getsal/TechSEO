from __future__ import annotations

import csv
import tempfile
import unittest
from pathlib import Path

from techseo_intelligence.ingest.pipeline import build_payload


class IngestTest(unittest.TestCase):
    def test_export_csv_and_issues_csv_import(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            export_path = Path(tmp) / "export.csv"
            issues_path = Path(tmp) / "issues.csv"
            domains_path = Path(tmp) / "domains.tsv"

            with export_path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(
                    handle,
                    fieldnames=[
                        "url",
                        "status_code",
                        "title",
                        "meta_description",
                        "h1",
                        "content_type",
                        "response_time",
                        "canonical_url",
                        "json_ld",
                        "analytics",
                        "internal_links",
                        "external_links",
                        "lang",
                        "robots",
                    ],
                )
                writer.writeheader()
                writer.writerow(
                    {
                        "url": "https://www.example.com/",
                        "status_code": "200",
                        "title": "Home",
                        "meta_description": "Desc",
                        "h1": "Home",
                        "content_type": "text/html",
                        "response_time": "120",
                        "canonical_url": "https://www.example.com/",
                        "json_ld": "1 scripts",
                        "analytics": "",
                        "internal_links": "10 internal links",
                        "external_links": "1 external links",
                        "lang": "en",
                        "robots": "",
                    }
                )

            issues_path.write_text("url,type,category,issue,details\nhttps://www.example.com/,warning,SEO,Title Too Long,Title is long\n", encoding="utf-8")
            domains_path.write_text("name\turl\tdomain\tmatch\nExample\thttps://www.example.com/\texample.com\t*example.com/*\n", encoding="utf-8")

            payload = build_payload([str(export_path)], [], [str(issues_path)], str(domains_path))

        self.assertEqual(len(payload["urls"]), 1)
        self.assertEqual(payload["urls"][0]["domain"], "example.com")
        self.assertEqual(payload["urls"][0]["internal_links"], 10)
        self.assertEqual(len(payload["issues"]), 1)
        self.assertEqual(payload["domain_registry"][0]["domain"], "example.com")


if __name__ == "__main__":
    unittest.main()
