#!/usr/bin/env python3
"""The release job's GitHub steps (.github/workflows/cli-release.yml).

    python3 scripts/release_job.py find [--tag v0.17.0] [--force]
    python3 scripts/release_job.py merge-waiting --tag v0.17.0 [--dry-run]

`find` names the Actual CLI release to document and prints `key=value` lines
for $GITHUB_OUTPUT. `merge-waiting` merges each open pull request labelled
`awaits-cli-release` once the release meets every condition its body names:

    CLI pull request: https://github.com/actual-software/actual-cli/pull/123
    Minimum CLI version: 0.17.0

A pull request that meets them but can't merge (it lacks an approval, or it
conflicts) gets one comment per head commit saying why. Both commands read
GITHUB_TOKEN or GH_TOKEN; actual-cli is public, so the workflow's own token
reads it, and writes go only to this repository.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cli_reference import read_documented_version, version_key  # noqa: E402

CLI_REPO = "actual-software/actual-cli"
LABEL = "awaits-cli-release"
COMMENT_MARK = "<!-- cli-release-job: {sha} -->"

CLI_PR_LINE = re.compile(r"^[ \t>*_-]*CLI pull requests?:[ \t]*(.+)$", re.I | re.M)
MIN_VERSION_LINE = re.compile(r"^[ \t>*_-]*Minimum CLI version:[ \t]*`?v?(\d+\.\d+\.\d+)`?[ \t]*$", re.I | re.M)
CLI_PR_REF = re.compile(r"(?:github\.com/actual-software/actual-cli/pull/|actual-software/actual-cli#)(\d+)")


class GitHubError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"HTTP {status}: {message}")
        self.status = status
        self.message = message


class GitHub:
    """The few REST calls the job makes, with the token the workflow gives it."""

    def __init__(self, token: str, api: str = "https://api.github.com"):
        self.token = token
        self.api = api.rstrip("/")

    def request(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.api + path, data=data, method=method)
        req.add_header("Accept", "application/vnd.github+json")
        req.add_header("X-GitHub-Api-Version", "2022-11-28")
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        if data is not None:
            req.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as err:
            try:
                message = json.loads(err.read() or b"{}").get("message", err.reason)
            except ValueError:
                message = str(err.reason)
            raise GitHubError(err.code, message) from None

    def get(self, path: str):
        return self.request("GET", path)

    def get_all(self, path: str) -> list:
        items, page = [], 1
        joiner = "&" if "?" in path else "?"
        while True:
            batch = self.get(f"{path}{joiner}per_page=100&page={page}")
            items.extend(batch)
            if len(batch) < 100:
                return items
            page += 1


@dataclass
class Conditions:
    cli_prs: list[int] = field(default_factory=list)
    min_version: str | None = None

    @property
    def empty(self) -> bool:
        return not self.cli_prs and self.min_version is None


def parse_conditions(body: str | None) -> Conditions:
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    found = Conditions()
    for line in CLI_PR_LINE.findall(body):
        for number in CLI_PR_REF.findall(line):
            if int(number) not in found.cli_prs:
                found.cli_prs.append(int(number))
    versions = MIN_VERSION_LINE.findall(body)
    if versions:
        found.min_version = max(versions, key=version_key)
    return found


def release_carries(gh: GitHub, number: int, tag: str) -> tuple[bool, str]:
    pr = gh.get(f"/repos/{CLI_REPO}/pulls/{number}")
    if not pr.get("merged_at"):
        return False, f"actual-cli #{number} isn't merged"
    sha = pr["merge_commit_sha"]
    compare = gh.get(f"/repos/{CLI_REPO}/compare/{sha}...{tag}")
    if compare.get("behind_by") == 0:
        return True, f"{tag} carries actual-cli #{number}"
    return False, f"{tag} doesn't carry actual-cli #{number} yet"


def evaluate(gh: GitHub, body: str | None, tag: str) -> tuple[bool, list[str]]:
    """Whether the release meets every condition the body names, with the reasons."""
    conditions = parse_conditions(body)
    if conditions.empty:
        return False, ["names no 'CLI pull request:' or 'Minimum CLI version:' line"]
    reasons, ready = [], True
    for number in conditions.cli_prs:
        ok, reason = release_carries(gh, number, tag)
        ready = ready and ok
        reasons.append(reason)
    if conditions.min_version:
        ok = version_key(tag.lstrip("v")) >= version_key(conditions.min_version)
        ready = ready and ok
        reasons.append(
            f"{tag} {'reaches' if ok else 'is below'} the minimum CLI version {conditions.min_version}"
        )
    return ready, reasons


def _already_commented(gh: GitHub, repo: str, number: int, sha: str) -> bool:
    mark = COMMENT_MARK.format(sha=sha)
    comments = gh.get_all(f"/repos/{repo}/issues/{number}/comments")
    return any(mark in (c.get("body") or "") for c in comments)


def merge_waiting(gh: GitHub, repo: str, tag: str, dry_run: bool = False) -> list[dict]:
    results = []
    pulls = gh.get_all(f"/repos/{repo}/pulls?state=open")
    for pr in pulls:
        if LABEL not in {label["name"] for label in pr.get("labels", [])}:
            continue
        number, sha = pr["number"], pr["head"]["sha"]
        row = {"number": number, "title": pr["title"], "outcome": "waiting", "reasons": []}
        results.append(row)
        if pr.get("draft"):
            row["reasons"] = ["is a draft"]
            continue
        try:
            ready, reasons = evaluate(gh, pr.get("body"), tag)
        except GitHubError as err:
            row["outcome"], row["reasons"] = "unknown", [f"couldn't read its conditions: {err}"]
            continue
        row["reasons"] = list(reasons)
        if not ready:
            continue
        if dry_run:
            row["outcome"] = "would merge"
            continue
        try:
            gh.request("PUT", f"/repos/{repo}/pulls/{number}/merge", {"merge_method": "squash", "sha": sha})
            row["outcome"] = "merged"
        except GitHubError as err:
            row["outcome"] = "not merged"
            row["reasons"].append(err.message)
            try:
                if not _already_commented(gh, repo, number, sha):
                    gh.request(
                        "POST",
                        f"/repos/{repo}/issues/{number}/comments",
                        {
                            "body": (
                                f"Actual CLI {tag} meets this pull request's conditions "
                                f"({'; '.join(reasons)}), but the release job couldn't merge it: {err.message}. "
                                "Approve its latest commit or resolve the conflict, and the next run merges it.\n\n"
                                + COMMENT_MARK.format(sha=sha)
                            )
                        },
                    )
            except GitHubError as comment_err:
                row["reasons"].append(f"couldn't comment: {comment_err.message}")
    return results


def summary_table(tag: str, results: list[dict]) -> str:
    lines = [f"### Pull requests labelled `{LABEL}`, against Actual CLI {tag}", ""]
    if not results:
        return "\n".join(lines + ["None open."])
    lines += ["| Pull request | Outcome | Why |", "| --- | --- | --- |"]
    for row in results:
        why = "; ".join(row["reasons"]).replace("|", "\\|")
        lines.append(f"| #{row['number']} {row['title'].replace('|', '/')} | {row['outcome']} | {why} |")
    return "\n".join(lines)


def find(gh: GitHub, repo: str, root: Path, tag: str | None, force: bool) -> dict[str, str]:
    latest = gh.get(f"/repos/{CLI_REPO}/releases/latest")
    release = gh.get(f"/repos/{CLI_REPO}/releases/tags/{tag}") if tag else latest
    version = release["tag_name"].lstrip("v")
    documented = read_documented_version(root) or ""
    needed = force or not documented or version_key(version) > version_key(documented)
    branch = f"cli-release/{release['tag_name']}"
    existing = ""
    if needed:
        owner = repo.split("/")[0]
        open_prs = gh.get(f"/repos/{repo}/pulls?state=open&head={owner}:{branch}")
        if open_prs:
            existing, needed = open_prs[0]["html_url"], False
    return {
        "tag": release["tag_name"],
        "version": version,
        "date": (release.get("published_at") or "")[:10],
        "latest_tag": latest["tag_name"],
        "documented": documented,
        "needed": "true" if needed else "false",
        "branch": branch,
        "existing_pr": existing,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    f = sub.add_parser("find", help="name the release to document")
    f.add_argument("--tag", default="", help="a release tag to document instead of the latest")
    f.add_argument("--force", action="store_true", help="regenerate even when the pages already describe it")
    f.add_argument("--root", default=".")
    m = sub.add_parser("merge-waiting", help=f"merge the {LABEL} pull requests the release meets")
    m.add_argument("--tag", required=True, help="the latest Actual CLI release tag")
    m.add_argument("--dry-run", action="store_true", help="report without merging or commenting")
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    gh = GitHub(token, os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    repo = os.environ.get("GITHUB_REPOSITORY", "actual-software/docs")

    if args.command == "find":
        for key, value in find(gh, repo, Path(args.root), args.tag or None, args.force).items():
            print(f"{key}={value}")
        return 0

    results = merge_waiting(gh, repo, args.tag, args.dry_run)
    table = summary_table(args.tag, results)
    print(table)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a") as handle:
            handle.write(table + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
