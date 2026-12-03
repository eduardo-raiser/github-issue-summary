#!/usr/bin/env python3
"""Summarize the open issues of a GitHub repository by label and age.

Usage:
    python3 issue_summary.py OWNER/REPO [--format text|markdown|json] [--oldest N]

Set the GITHUB_TOKEN environment variable to read private repositories
or to get a higher API rate limit.
"""

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from statistics import median

API_ROOT = "https://api.github.com"
UNLABELED = "(unlabeled)"
# (column name, upper limit in days, exclusive); None means no limit
AGE_BUCKETS = [("<7d", 7), ("7-29d", 30), ("30-89d", 90), ("90d+", None)]


class GitHubError(Exception):
    """A request to the GitHub API failed."""


def next_page_url(link_header):
    """Return the rel="next" URL from a Link header, or None."""
    match = re.search(r'<([^>]+)>;\s*rel="next"', link_header or "")
    return match.group(1) if match else None


def api_get(url, token=None):
    """GET one API page. Return (decoded JSON, next page URL or None)."""
    request = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "issue-summary-script",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    if token:
        # Not forwarded if the server redirects somewhere else.
        request.add_unredirected_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response), next_page_url(response.headers.get("Link"))
    except urllib.error.HTTPError as err:
        if err.code in (403, 429) and err.headers.get("X-RateLimit-Remaining") == "0":
            reset = int(err.headers.get("X-RateLimit-Reset", 0))
            when = datetime.fromtimestamp(reset).strftime("%H:%M:%S")
            raise GitHubError(f"Rate limit reached; resets at {when}. "
                              "Setting GITHUB_TOKEN raises the limit.") from err
        hints = {
            401: "Bad or expired token.",
            403: "Access forbidden. Check the token's permissions.",
            404: "Repository not found, or the token cannot see it.",
        }
        hint = hints.get(err.code, err.reason)
        raise GitHubError(f"GitHub returned HTTP {err.code}: {hint}") from err
    except urllib.error.URLError as err:
        raise GitHubError(f"Could not reach GitHub: {err.reason}") from err


def fetch_open_issues(repo, token=None, get=api_get):
    """Return all open issues of a repo, leaving out pull requests."""
    url = f"{API_ROOT}/repos/{repo}/issues?state=open&per_page=100"
    issues = []
    while url:
        if not url.startswith(API_ROOT + "/"):
            raise GitHubError(f"Refusing to follow unexpected URL: {url}")
        page, url = get(url, token)
        # The issues endpoint also returns pull requests.
        issues.extend(item for item in page if "pull_request" not in item)
    return issues


def age_in_days(issue, now):
    created = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    return max((now - created).days, 0)


def bucket_for(days):
    for name, limit in AGE_BUCKETS:
        if limit is None or days < limit:
            return name


def stats(ages):
    buckets = {name: 0 for name, _ in AGE_BUCKETS}
    for days in ages:
        buckets[bucket_for(days)] += 1
    return {
        "count": len(ages),
        "buckets": buckets,
        "median_age_days": median(ages) if ages else 0,
        "max_age_days": max(ages, default=0),
    }


def summarize(issues, now=None, oldest=5):
    """Build the summary. An issue with several labels counts under each."""
    now = now or datetime.now(timezone.utc)
    by_label = {}
    for issue in issues:
        names = [label["name"] for label in issue.get("labels", [])]
        for name in names or [UNLABELED]:
            by_label.setdefault(name, []).append(age_in_days(issue, now))

    labels = [{"label": name, **stats(ages)} for name, ages in by_label.items()]
    labels.sort(key=lambda row: (-row["count"], row["label"].lower()))

    ranked = sorted(issues, key=lambda issue: issue["created_at"])[:oldest]
    return {
        "total": stats([age_in_days(issue, now) for issue in issues]),
        "labels": labels,
        "oldest": [{
            "number": issue["number"],
            "title": issue["title"],
            "age_days": age_in_days(issue, now),
            "url": issue["html_url"],
        } for issue in ranked],
    }


def table_rows(summary):
    header = ["Label", "Open", *(name for name, _ in AGE_BUCKETS),
              "Median age", "Oldest"]
    rows = [
        [row["label"], str(row["count"]),
         *(str(row["buckets"][name]) for name, _ in AGE_BUCKETS),
         f'{row["median_age_days"]:g}d', f'{row["max_age_days"]}d']
        for row in summary["labels"] + [{"label": "All issues", **summary["total"]}]
    ]
    return header, rows


def render_text(repo, summary):
    header, rows = table_rows(summary)
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]

    def line(cells):
        return "  ".join(
            cell.ljust(width) if i == 0 else cell.rjust(width)
            for i, (cell, width) in enumerate(zip(cells, widths)))

    rule = "-" * len(line(header))
    out = [f"Open issues in {repo}: {summary['total']['count']}", "",
           line(header), rule, *map(line, rows[:-1]), rule, line(rows[-1])]
    if summary["oldest"]:
        out += ["", "Oldest open issues:"]
        out += [f"  #{i['number']} ({i['age_days']}d) {i['title']}\n    {i['url']}"
                for i in summary["oldest"]]
    return "\n".join(out)


def render_markdown(repo, summary):
    def escape(text):
        return text.replace("\\", "\\\\").replace("|", "\\|")

    header, rows = table_rows(summary)
    out = [f"## Open issues in {repo}: {summary['total']['count']}", "",
           "| " + " | ".join(header) + " |",
           "|---|" + "---:|" * (len(header) - 1)]
    out += ["| " + " | ".join(map(escape, row)) + " |" for row in rows]
    if summary["oldest"]:
        out += ["", "### Oldest open issues", ""]
        out += [f"- [#{i['number']}]({i['url']}) {escape(i['title'])} "
                f"({i['age_days']} days)" for i in summary["oldest"]]
    return "\n".join(out)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Summarize open GitHub issues by label and age.")
    parser.add_argument("repo", help="repository as OWNER/REPO")
    parser.add_argument("--format", choices=["text", "markdown", "json"],
                        default="text")
    parser.add_argument("--oldest", type=int, default=5,
                        help="how many of the oldest issues to list (default: 5)")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", args.repo):
        parser.error("repo must look like OWNER/REPO")
    if args.oldest < 0:
        parser.error("--oldest cannot be negative")
    return args


def main(argv=None):
    args = parse_args(argv)
    try:
        issues = fetch_open_issues(args.repo, os.environ.get("GITHUB_TOKEN"))
    except GitHubError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    summary = summarize(issues, oldest=args.oldest)
    if args.format == "json":
        print(json.dumps({"repo": args.repo, **summary}, indent=2))
    elif args.format == "markdown":
        print(render_markdown(args.repo, summary))
    else:
        print(render_text(args.repo, summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
