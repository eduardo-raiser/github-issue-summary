import unittest
from datetime import datetime, timedelta, timezone

import issue_summary as s

NOW = datetime(2026, 1, 31, tzinfo=timezone.utc)


def issue(number, days_old, *labels, **extra):
    created = (NOW - timedelta(days=days_old)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"number": number, "title": f"Issue {number}", "created_at": created,
            "html_url": f"https://github.com/o/r/issues/{number}",
            "labels": [{"name": name} for name in labels], **extra}


class SummaryTests(unittest.TestCase):
    def test_bucket_edges(self):
        got = [s.bucket_for(d) for d in (0, 6, 7, 29, 30, 89, 90)]
        self.assertEqual(got, ["<7d", "<7d", "7-29d", "7-29d",
                               "30-89d", "30-89d", "90d+"])

    def test_labels_and_totals(self):
        result = s.summarize(
            [issue(1, 2, "bug"), issue(2, 40, "bug", "docs"), issue(3, 100)],
            now=NOW, oldest=1)
        rows = {row["label"]: row for row in result["labels"]}
        self.assertEqual(rows["bug"]["count"], 2)
        self.assertEqual(rows["bug"]["median_age_days"], 21)
        self.assertEqual(rows[s.UNLABELED]["buckets"]["90d+"], 1)
        self.assertEqual(result["total"]["count"], 3)
        self.assertEqual(result["oldest"][0]["number"], 3)

    def test_pagination_skips_pull_requests(self):
        second = s.API_ROOT + "/page2"
        pages = {
            s.API_ROOT + "/repos/o/r/issues?state=open&per_page=100":
                ([issue(1, 1), issue(2, 1, pull_request={})], second),
            second: ([issue(3, 1)], None),
        }
        got = s.fetch_open_issues("o/r", get=lambda url, token: pages[url])
        self.assertEqual([i["number"] for i in got], [1, 3])

    def test_rejects_foreign_next_page(self):
        with self.assertRaises(s.GitHubError):
            s.fetch_open_issues(
                "o/r", get=lambda url, token: ([], "https://example.com/x"))

    def test_link_header(self):
        header = '<https://api.github.com/a?page=2>; rel="next", <x>; rel="last"'
        self.assertEqual(s.next_page_url(header), "https://api.github.com/a?page=2")
        self.assertIsNone(s.next_page_url(None))

    def test_renderers(self):
        result = s.summarize([issue(1, 2, "a|b")], now=NOW)
        self.assertIn("All issues", s.render_text("o/r", result))
        self.assertIn("a\\|b", s.render_markdown("o/r", result))

    def test_empty_repo(self):
        result = s.summarize([], now=NOW)
        self.assertEqual(result["total"]["count"], 0)
        self.assertIn(": 0", s.render_text("o/r", result))


if __name__ == "__main__":
    unittest.main()
