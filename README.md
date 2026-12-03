# GitHub Issue Summary

A command-line tool that summarizes the open issues of a repository by label and age, to help with triage and backlog reviews.

## GitHub API integration

Reads open issues through the GitHub REST API (`GET /repos/{owner}/{repo}/issues`), follows pagination, leaves out pull requests and reports rate limit errors.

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

## Output

- Open issue count per label, split into age groups: under 7, 7-29, 30-89 and 90 or more days
- Median and maximum age per label
- The oldest open issues, with links

Age is measured from the date an issue was created. An issue with several labels is counted under each one, so label rows can add up to more than the total.

## Tests

```bash
python3 -m unittest -v
```
