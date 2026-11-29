"""정기 공시가 ASML 기술 뉴스를 덮거나 캐시에서 되살아나지 않는지 검사한다."""

import importlib.util
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from trend_tracker import asml, news_http
from trend_tracker.news_selection import is_routine_disclosure
from trend_tracker.rss import Article


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def article(title, age=1):
    now = datetime.now(timezone.utc)
    return Article("asml", "ASML", title,
                   "https://investor.asml.com/news-releases/" + str(age),
                   (now - timedelta(days=age)).isoformat(), "Official ASML release", now.isoformat())


BUYBACK = "ASML reports transactions under its current share buyback program"


class NewsSelectionTests(unittest.TestCase):
    def test_only_recurring_transaction_reports_are_excluded(self):
        self.assertTrue(is_routine_disclosure(article(BUYBACK).to_dict()))
        self.assertTrue(is_routine_disclosure(article("ASML reports transactions under its share-repurchase programme").to_dict()))
        for title in ("ASML announces new share buyback program", "ASML reports Q3 results",
                      "ASML and Intel reach High NA EUV milestone"):
            self.assertFalse(is_routine_disclosure(article(title).to_dict()))
        self.assertFalse(is_routine_disclosure({"company": "Intel", "title": BUYBACK}))

    def test_collector_preserves_technology_and_results_across_channels(self):
        tech = article("ASML High NA EUV milestone", 2)
        results = article("ASML reports Q3 results", 3)
        buyback = article(BUYBACK)
        stories = [(tech, ["euv"], "Technology story", "high")]
        with patch.object(asml, "_request", return_value=b"official source"), \
             patch.object(asml, "parse_press_list", return_value=[results]), \
             patch.object(asml, "parse_rss", return_value=[buyback, tech]), \
             patch.object(asml, "_technology_stories", return_value=stories), \
             patch.object(news_http, "CHANNELS", []):
            rows = asml.fetch_asml_news()
        self.assertEqual({row[0].title for row in rows}, {tech.title, results.title})
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(check["status"] == "ok" for check in news_http.CHANNELS))

    def test_collection_failure_does_not_restore_cached_transaction_notices(self):
        module = load_script("run_daily_collection")
        tech = article("ASML EUV technology update", 2).to_dict()
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            published, raw, output = [directory / name for name in ("published.json", "raw.json", "out.json")]
            published.write_text(json.dumps({"articles": [article(BUYBACK).to_dict(), tech],
                "collection_sources": [{"company": "ASML", "last_success_at": "2026-10-01T00:00:00Z"}]}))
            result = {"rows": [], "checks": [{"name": "press", "status": "failed"}], "retry_count": 0}
            with patch.multiple(module, PUBLISHED_PATH=published, INPUT_PATHS=(raw,), OUTPUT_PATH=output,
                    COLLECTORS=(directory / "fetch_asml_news.py",), COMPANIES=("ASML",),
                    source_urls=lambda: {}, run_collector=lambda *args: result):
                module.main()
            payload = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual([row["title"] for row in payload["articles"]], [tech["title"]])
        self.assertEqual(payload["collection_sources"][0]["status"], "cached_after_error")
        self.assertEqual(payload["company_counts"], {"ASML": 1})

    def test_publication_cleans_old_input_and_recounts_company_health(self):
        builder, validator = load_script("build_site"), load_script("validate_data_quality")
        tech = article("ASML EUV technology update", 2).to_dict()
        now = datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory() as directory:
            source, output = [Path(directory) / name for name in ("source.json", "site.json")]
            source.write_text(json.dumps({"generated_at": now, "article_count": 2,
                "company_counts": {"ASML": 2, "Micron": 0},
                "collection_sources": [{"company": "ASML", "status": "cached_after_error", "article_count": 2,
                    "latest_published_at": now}], "articles": [article(BUYBACK).to_dict(), tech]}))
            with patch.multiple(builder, INPUT_PATH=source, OUTPUT_PATH=output,
                    _translation_cache=lambda: {}, _validated_analysis_cache=lambda: ({}, {}),
                    _published_analysis_cache=lambda: {}, _monthly_trend_cache=lambda: {}):
                builder.main()
            payload = json.loads(output.read_text(encoding="utf-8"))
        self.assertEqual(payload["article_count"], 1)
        self.assertEqual(payload["company_counts"], {"ASML": 1, "Micron": 0})
        self.assertEqual(payload["collection_sources"][0]["article_count"], 1)
        self.assertEqual(payload["collection_sources"][0]["latest_published_at"], tech["published_at"])
        report, _ = validator.build_report(payload)
        self.assertEqual(report["errors"], [])
        payload["articles"].append({**payload["articles"][0], "title": BUYBACK})
        report, _ = validator.build_report(payload)
        self.assertTrue(any("정기 자사주 거래 공시" in error for error in report["errors"]))


if __name__ == "__main__":
    unittest.main()
