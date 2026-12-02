#!/usr/bin/env python3
"""The release job's GitHub steps (.github/workflows/cli-release.yml).

    python3 scripts/release_job.py find [--tag v0.17.0] [--force]
    python3 scripts/release_job.py merge-waiting --tag v0.17.0 [--plugin-tag v3.5.0] [--dry-run]

`find` names the Actual CLI release to document and prints `key=value` lines
for $GITHUB_OUTPUT. `merge-waiting` checks each open pull request labelled
`awaits-cli-release`, `awaits-plugin-release` or both against the latest
Actual CLI release and the latest plugin release, using the lines its body
names for each label:

    CLI pull request: https://github.com/actual-software/actual-cli/pull/123
    Minimum CLI version: 0.17.0
    Plugin pull request: https://github.com/actual-software/actual-plugin/pull/45
    Minimum plugin version: 3.5.0

When the releases meet every label's conditions, it merges the pull request.
When they meet one label's conditions but not the other's, it removes the met
label and comments, so the pull request waits only for the other release. A
pull request that meets them all but can't merge (it lacks an approval, or it
conflicts) gets one comment per head commit saying why. Both commands read
GITHUB_TOKEN or GH_TOKEN; actual-cli and actual-plugin are public, so the
workflow's own token reads them, and writes go only to this repository.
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
PLUGIN_REPO = "actual-software/actual-plugin"
COMMENT_MARK = "<!-- cli-release-job: {sha} -->"


@dataclass(frozen=True)
class Product:
    """A product a docs pull request can wait for, and how its body names the wait."""

    name: str  # as the job's comments and reasons say it
    word: str  # the word the body's lines use: "CLI" or "plugin"
    repo: str
    label: str

    @property
    def short(self) -> str:
        return self.repo.split("/")[1]

    def pr_line(self) -> re.Pattern:
        return re.compile(rf"^[ \t>*_-]*{self.word} pull requests?:[ \t]*(.+)$", re.I | re.M)

    def min_version_line(self) -> re.Pattern:
        return re.compile(
            rf"^[ \t>*_-]*Minimum {self.word} version:[ \t]*`?v?(\d+\.\d+\.\d+)`?[ \t]*$", re.I | re.M
        )

    def pr_ref(self) -> re.Pattern:
        return re.compile(rf"(?:github\.com/{self.repo}/pull/|{self.repo}#)(\d+)")


CLI = Product("Actual CLI", "CLI", CLI_REPO, "awaits-cli-release")
PLUGIN = Product("plugin", "plugin", PLUGIN_REPO, "awaits-plugin-release")
PRODUCTS = (CLI, PLUGIN)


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
    prs: list[int] = field(default_factory=list)
    min_version: str | None = None

    @property
    def empty(self) -> bool:
        return not self.prs and self.min_version is None


def parse_conditions(body: str | None, product: Product = CLI) -> Conditions:
    body = re.sub(r"<!--.*?-->", "", body or "", flags=re.S)
    found = Conditions()
    for line in product.pr_line().findall(body):
        for number in product.pr_ref().findall(line):
            if int(number) not in found.prs:
                found.prs.append(int(number))
    versions = product.min_version_line().findall(body)
    if versions:
        found.min_version = max(versions, key=version_key)
    return found


def release_carries(gh: GitHub, number: int, tag: str, product: Product = CLI) -> tuple[bool, str]:
    pr = gh.get(f"/repos/{product.repo}/pulls/{number}")
    if not pr.get("merged_at"):
        return False, f"{product.short} #{number} isn't merged"
    sha = pr["merge_commit_sha"]
    compare = gh.get(f"/repos/{product.repo}/compare/{sha}...{tag}")
    if compare.get("behind_by") == 0:
        return True, f"{product.name} {tag} carries {product.short} #{number}"
    return False, f"{product.name} {tag} doesn't carry {product.short} #{number} yet"


def evaluate(gh: GitHub, body: str | None, tag: str, product: Product = CLI) -> tuple[bool, list[str]]:
    """Whether the product's release meets every condition the body names for it, with the reasons."""
    conditions = parse_conditions(body, product)
    if conditions.empty:
        w = product.word
        return False, [f"names no '{w} pull request:' or 'Minimum {w} version:' line"]
    reasons, ready = [], True
    for number in conditions.prs:
        ok, reason = release_carries(gh, number, tag, product)
        ready = ready and ok
        reasons.append(reason)
    if conditions.min_version:
        ok = version_key(tag.lstrip("v")) >= version_key(conditions.min_version)
        ready = ready and ok
        reasons.append(
            f"{product.name} {tag} {'reaches' if ok else 'is below'} the minimum {product.word} version {conditions.min_version}"
        )
    return ready, reasons


def _already_commented(gh: GitHub, repo: str, number: int, sha: str) -> bool:
    mark = COMMENT_MARK.format(sha=sha)
    comments = gh.get_all(f"/repos/{repo}/issues/{number}/comments")
    return any(mark in (c.get("body") or "") for c in comments)


def merge_waiting(
    gh: GitHub, repo: str, tag: str, dry_run: bool = False, plugin_tag: str | None = None
) -> list[dict]:
    """Merge the labelled pull requests every release they wait for meets.

    `tag` is the latest Actual CLI release and `plugin_tag` the latest plugin
    release. A pull request that waits for both, and that one release meets,
    loses that label and keeps waiting for the other.
    """
    tags = {CLI.label: tag, PLUGIN.label: plugin_tag}
    results = []
    pulls = gh.get_all(f"/repos/{repo}/pulls?state=open")
    for pr in pulls:
        labels = {label["name"] for label in pr.get("labels", [])}
        waits = [p for p in PRODUCTS if p.label in labels]
        if not waits:
            continue
        number, sha = pr["number"], pr["head"]["sha"]
        row = {"number": number, "title": pr["title"], "outcome": "waiting", "reasons": []}
        results.append(row)
        if pr.get("draft"):
            row["reasons"] = ["is a draft"]
            continue
        met, unmet = [], []
        try:
            for product in waits:
                if not tags[product.label]:
                    ready, reasons = False, [f"no {product.name} release to check against"]
                else:
                    ready, reasons = evaluate(gh, pr.get("body"), tags[product.label], product)
                (met if ready else unmet).append((product, reasons))
                row["reasons"] += reasons
        except GitHubError as err:
            row["outcome"], row["reasons"] = "unknown", [f"couldn't read its conditions: {err}"]
            continue
        if unmet and met:
            _drop_met_labels(gh, repo, number, met, unmet, row, dry_run)
            continue
        if unmet:
            continue
        reasons = row["reasons"]
        if dry_run:
            row["outcome"] = "would merge"
            continue
        try:
            gh.request("PUT", f"/repos/{repo}/pulls/{number}/merge", {"merge_method": "merge", "sha": sha})
            row["outcome"] = "merged"
        except GitHubError as err:
            row["outcome"] = "not merged"
            row["reasons"] = reasons + [err.message]
            try:
                if not _already_commented(gh, repo, number, sha):
                    gh.request(
                        "POST",
                        f"/repos/{repo}/issues/{number}/comments",
                        {
                            "body": (
                                f"The latest releases meet this pull request's conditions "
                                f"({'; '.join(reasons)}), but the release job couldn't merge it: {err.message}. "
                                "Approve its latest commit or resolve the conflict, and the next run merges it.\n\n"
                                + COMMENT_MARK.format(sha=sha)
                            )
                        },
                    )
            except GitHubError as comment_err:
                row["reasons"].append(f"couldn't comment: {comment_err.message}")
    return results


def _drop_met_labels(gh: GitHub, repo: str, number: int, met, unmet, row: dict, dry_run: bool) -> None:
    """Remove the labels whose release has come, so the pull request waits only for the rest."""
    names = [product.label for product, _ in met]
    if dry_run:
        row["outcome"] = "would remove " + ", ".join(names)
        return
    try:
        for name in names:
            gh.request("DELETE", f"/repos/{repo}/issues/{number}/labels/{name}")
    except GitHubError as err:
        row["outcome"] = "label not removed"
        row["reasons"].append(err.message)
        return
    row["outcome"] = "removed " + ", ".join(names)
    met_text = "; ".join(r for _, reasons in met for r in reasons)
    still = " and ".join(f"a {product.name} release" for product, _ in unmet)
    still_reasons = "; ".join(r for _, reasons in unmet for r in reasons)
    try:
        gh.request(
            "POST",
            f"/repos/{repo}/issues/{number}/comments",
            {
                "body": (
                    f"{met_text}, so the release job removed `{'`, `'.join(names)}`. "
                    f"This pull request still waits for {still} ({still_reasons}), "
                    "and the job merges it once that release meets its lines too."
                )
            },
        )
    except GitHubError as comment_err:
        row["reasons"].append(f"couldn't comment: {comment_err.message}")


def summary_table(tag: str, results: list[dict], plugin_tag: str | None = None) -> str:
    against = f"Actual CLI {tag}" + (f" and plugin {plugin_tag}" if plugin_tag else "")
    lines = [f"### Pull requests labelled `{CLI.label}` or `{PLUGIN.label}`, against {against}", ""]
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
    m = sub.add_parser("merge-waiting", help="merge the labelled pull requests the latest releases meet")
    m.add_argument("--tag", required=True, help="the latest Actual CLI release tag")
    m.add_argument("--plugin-tag", default="", help="the latest plugin release tag (default: read it from GitHub)")
    m.add_argument("--dry-run", action="store_true", help="report without merging or commenting")
    args = parser.parse_args(argv)

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    gh = GitHub(token, os.environ.get("GITHUB_API_URL", "https://api.github.com"))
    repo = os.environ.get("GITHUB_REPOSITORY", "actual-software/docs")

    if args.command == "find":
        for key, value in find(gh, repo, Path(args.root), args.tag or None, args.force).items():
            print(f"{key}={value}")
        return 0

    plugin_tag = args.plugin_tag or gh.get(f"/repos/{PLUGIN_REPO}/releases/latest")["tag_name"]
    results = merge_waiting(gh, repo, args.tag, args.dry_run, plugin_tag)
    table = summary_table(args.tag, results, plugin_tag)
    print(table)
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a") as handle:
            handle.write(table + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
