import json
import tempfile
import unittest
from pathlib import Path

from scripts.sync_newsletter_endpoint import sync_endpoint


class NewsletterEndpointTests(unittest.TestCase):
    def test_legacy_endpoint_stays_identical_after_a_news_update(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "latest.json"
            destination = root / "Aiproject" / "data" / "latest.json"
            for count in (1, 2):
                payload = {
                    "generated_at": "2026-12-02T01:00:00+00:00",
                    "articles": [{"title": "공식 뉴스"}] * count,
                }
                source.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                sync_endpoint(source, destination)
                self.assertEqual(source.read_bytes(), destination.read_bytes())

    def test_invalid_news_does_not_replace_last_working_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / "latest.json"
            destination = root / "legacy.json"
            destination.write_text("last working copy", encoding="utf-8")
            for content in ('<html>404</html>', '{}', '{"articles":[]}',
                            '{"articles":[],"generated_at":"invalid"}'):
                with self.subTest(content=content):
                    source.write_text(content, encoding="utf-8")
                    with self.assertRaises((ValueError, json.JSONDecodeError)):
                        sync_endpoint(source, destination)
                    self.assertEqual(destination.read_text(encoding="utf-8"), "last working copy")


if __name__ == "__main__":
    unittest.main()
