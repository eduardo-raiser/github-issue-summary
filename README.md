# GitHub Issue Summary

[![Tests](https://github.com/eduardo-raiser/github-issue-summary/actions/workflows/tests.yml/badge.svg)](https://github.com/eduardo-raiser/github-issue-summary/actions/workflows/tests.yml)

A command-line tool that summarizes the open issues of a repository by label and age, to help with triage and backlog reviews.

## GitHub API integration

Reads open issues through the GitHub REST API (`GET /repos/{owner}/{repo}/issues`), follows pagination, leaves out pull requests and reports rate limit errors.

## Sample output

Excerpt from `python3 issue_summary.py cli/cli`, run in December 2026. Only the top labels and oldest issues are shown.

```text
Open issues in cli/cli: 1092

Label                   Open  <7d  7-29d  30-89d  90d+  Median age  Oldest
--------------------------------------------------------------------------
enhancement              727    2     17      28   680        784d   2555d
bug                      298    6     23      17   252        863d   2512d
gh-pr                    262    1      4      13   244      922.5d   2555d
core                     202    0      4       3   195     1424.5d   2555d
priority-3               181    5     21      12   143        907d   2472d
stale                    169    0      0      25   144        222d    418d
needs-triage             168    1      0       0   167        687d    985d
...
--------------------------------------------------------------------------
All issues              1092   10     40      46   996      811.5d   2555d

Oldest open issues:
  #136 (2555d) Add better messaging to address archived repos
    https://github.com/cli/cli/issues/136
  #166 (2543d) Add an easier upgrade command
    https://github.com/cli/cli/issues/166
  #229 (2514d) handle img tags in pr/issue view
    https://github.com/cli/cli/issues/229
```

## Requirements

Python 3.8 or later. No third-party packages.

## Usage

```bash
python3 issue_summary.py OWNER/REPO
python3 issue_summary.py OWNER/REPO --format markdown > report.md
python3 issue_summary.py OWNER/REPO --format json --oldest 10
```

### Authentication

Public repositories work without a token, at a low rate limit. For private repositories or a higher limit, create a fine-grained personal access token with read-only **Issues** permission, then:

```bash
export GITHUB_TOKEN="your-token"
```

Never commit the token to the repository.

## GitHub Actions

- **Tests** runs the unit tests on every push and pull request.
- **Issue report** runs every Monday and writes a Markdown report to the run's summary page. To run it on demand, open the **Actions** tab, choose **Issue report**, then **Run workflow**. You can enter any public repository, or leave the field blank to report on this one.

## Output

- Open issue count per label, split into age groups: under 7, 7-29, 30-89 and 90 or more days
- Median and maximum age per label
- The oldest open issues, with links

Age is measured from the date an issue was created. An issue with several labels is counted under each one, so label rows can add up to more than the total.

## Tests

```bash
python3 -m unittest -v
```

## License

[MIT](LICENSE)
