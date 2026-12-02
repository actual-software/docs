import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import release_job as job  # noqa: E402

DOCS = "actual-software/docs"


class FakeGitHub:
    """Answers the job's REST calls from dicts, and records its writes."""

    def __init__(self, cli_prs=None, contains=None, merge_error=None, comments=None, comment_error=None, plugin_prs=None):
        self.cli_prs = cli_prs or {}
        self.plugin_prs = plugin_prs or {}
        self.contains = contains or set()
        self.merge_error = merge_error
        self.comment_error = comment_error
        self.comments = comments or {}
        self.pulls = []
        self.writes = []
        self.releases = {"latest": {"tag_name": "v0.17.0", "published_at": "2026-11-30T10:00:00Z"}}

    def get(self, path):
        for repo, prs in ((job.CLI_REPO, self.cli_prs), (job.PLUGIN_REPO, self.plugin_prs)):
            if path.startswith(f"/repos/{repo}/pulls/"):
                number = int(path.rsplit("/", 1)[1])
                if number not in prs:
                    raise job.GitHubError(404, "Not Found")
                return prs[number]
        if "/compare/" in path:
            sha = path.rsplit("/", 1)[1].split("...")[0]
            return {"behind_by": 0 if sha in self.contains else 3}
        if path == f"/repos/{job.CLI_REPO}/releases/latest":
            return self.releases["latest"]
        if path.startswith(f"/repos/{job.CLI_REPO}/releases/tags/"):
            return {"tag_name": path.rsplit("/", 1)[1], "published_at": "2026-11-23T17:13:17Z"}
        if path.startswith(f"/repos/{DOCS}/pulls?state=open&head="):
            return [p for p in self.pulls if p.get("head_ref") and path.endswith(p["head_ref"])]
        raise AssertionError(f"unexpected GET {path}")

    def get_all(self, path):
        if path.startswith(f"/repos/{DOCS}/pulls?state=open"):
            return self.pulls
        if "/comments" in path:
            number = int(path.split("/issues/")[1].split("/")[0])
            return self.comments.get(number, [])
        raise AssertionError(f"unexpected list {path}")

    def request(self, method, path, body=None):
        self.writes.append((method, path, body))
        if path.endswith("/merge") and self.merge_error:
            raise job.GitHubError(405, self.merge_error)
        if path.endswith("/comments") and self.comment_error:
            raise job.GitHubError(403, self.comment_error)
        return {}


def pull(number, body, labels=("awaits-cli-release",), draft=False, sha="headsha"):
    return {
        "number": number,
        "title": f"Docs {number}",
        "body": body,
        "labels": [{"name": n} for n in labels],
        "draft": draft,
        "head": {"sha": sha},
    }


MERGED_960 = {"merged_at": "2026-11-20T00:00:00Z", "merge_commit_sha": "c960"}
MERGED_990 = {"merged_at": "2026-11-28T00:00:00Z", "merge_commit_sha": "c990"}
OPEN_995 = {"merged_at": None, "merge_commit_sha": "tmp"}


class ConditionTests(unittest.TestCase):
    def test_parse_lines(self):
        body = (
            "Covers the new flag.\n\n"
            "CLI pull request: https://github.com/actual-software/actual-cli/pull/960, actual-software/actual-cli#990\n"
            "- **Minimum CLI version:** `0.17.0`\n"
            "Mentions #12 and https://github.com/actual-software/actual-cli/pull/5 elsewhere.\n"
        )
        found = job.parse_conditions(body)
        self.assertEqual(found.prs, [960, 990])
        self.assertIsNone(found.min_version)
        found = job.parse_conditions("Minimum CLI version: v0.17.0\nMinimum CLI version: 0.18.1")
        self.assertEqual(found.min_version, "0.18.1")
        self.assertTrue(job.parse_conditions(None).empty)
        template = "<!--\nCLI pull request: https://github.com/actual-software/actual-cli/pull/123\nMinimum CLI version: 0.17.0\n-->"
        self.assertTrue(job.parse_conditions(template).empty)

    def test_parse_plugin_lines_apart_from_cli_lines(self):
        body = (
            "CLI pull request: https://github.com/actual-software/actual-cli/pull/960\n"
            "Plugin pull request: https://github.com/actual-software/actual-plugin/pull/92, actual-software/actual-cli#990\n"
            "Minimum plugin version: 3.5.2\n"
        )
        cli = job.parse_conditions(body, job.CLI)
        plugin = job.parse_conditions(body, job.PLUGIN)
        self.assertEqual((cli.prs, cli.min_version), ([960], None))
        self.assertEqual((plugin.prs, plugin.min_version), ([92], "3.5.2"))

    def test_evaluate(self):
        gh = FakeGitHub(cli_prs={960: MERGED_960, 990: MERGED_990, 995: OPEN_995}, contains={"c960"})
        carried = "CLI pull request: https://github.com/actual-software/actual-cli/pull/960"
        self.assertEqual(job.evaluate(gh, carried, "v0.17.0"), (True, ["Actual CLI v0.17.0 carries actual-cli #960"]))
        self.assertFalse(job.evaluate(gh, "CLI pull request: actual-software/actual-cli#990", "v0.17.0")[0])
        ready, reasons = job.evaluate(gh, "CLI pull request: actual-software/actual-cli#995", "v0.17.0")
        self.assertFalse(ready)
        self.assertEqual(reasons, ["actual-cli #995 isn't merged"])
        self.assertTrue(job.evaluate(gh, "Minimum CLI version: 0.17.0", "v0.17.0")[0])
        self.assertFalse(job.evaluate(gh, "Minimum CLI version: 0.17.1", "v0.17.0")[0])
        both = carried + "\nMinimum CLI version: 0.18.0"
        self.assertFalse(job.evaluate(gh, both, "v0.17.0")[0])
        self.assertEqual(job.evaluate(gh, "nothing", "v0.17.0")[0], False)


class MergeTests(unittest.TestCase):
    def test_merges_only_ready_labelled_pulls(self):
        gh = FakeGitHub(cli_prs={960: MERGED_960, 990: MERGED_990}, contains={"c960"})
        gh.pulls = [
            pull(1, "CLI pull request: actual-software/actual-cli#960", sha="s1"),
            pull(2, "CLI pull request: actual-software/actual-cli#990"),
            pull(3, "Minimum CLI version: 0.17.0", labels=()),
            pull(4, "Minimum CLI version: 0.17.0", draft=True),
            pull(5, "no conditions"),
        ]
        results = {r["number"]: r for r in job.merge_waiting(gh, DOCS, "v0.17.0")}
        self.assertEqual(results[1]["outcome"], "merged")
        self.assertEqual(results[2]["outcome"], "waiting")
        self.assertNotIn(3, results)
        self.assertEqual(results[4]["reasons"], ["is a draft"])
        self.assertEqual(results[5]["outcome"], "waiting")
        self.assertEqual(gh.writes, [("PUT", f"/repos/{DOCS}/pulls/1/merge", {"merge_method": "merge", "sha": "s1"})])

    def test_waiting_for_both_releases(self):
        """One release met: its label goes and the pull request waits. Both met: it merges."""
        gh = FakeGitHub(
            cli_prs={960: MERGED_960, 990: MERGED_990},
            plugin_prs={92: {"merged_at": "2026-12-01T00:00:00Z", "merge_commit_sha": "p92"}, 93: OPEN_995},
            contains={"c960", "p92"},
        )
        both = ("awaits-cli-release", "awaits-plugin-release")
        gh.pulls = [
            pull(1, "CLI pull request: actual-software/actual-cli#960\nPlugin pull request: actual-software/actual-plugin#93", labels=both),
            pull(2, "CLI pull request: actual-software/actual-cli#990\nPlugin pull request: actual-software/actual-plugin#92", labels=both),
            pull(3, "CLI pull request: actual-software/actual-cli#960\nPlugin pull request: actual-software/actual-plugin#92", labels=both, sha="s3"),
            pull(4, "Plugin pull request: actual-software/actual-plugin#92", labels=("awaits-plugin-release",), sha="s4"),
            pull(5, "Plugin pull request: actual-software/actual-plugin#93", labels=("awaits-plugin-release",)),
            pull(6, "Minimum plugin version: 3.6.0", labels=("awaits-plugin-release",)),
        ]
        results = {r["number"]: r for r in job.merge_waiting(gh, DOCS, "v0.17.0", plugin_tag="v3.5.0")}
        self.assertEqual(results[1]["outcome"], "removed awaits-cli-release")
        self.assertEqual(results[2]["outcome"], "removed awaits-plugin-release")
        self.assertEqual(results[3]["outcome"], "merged")
        self.assertEqual(results[4]["outcome"], "merged")
        self.assertEqual(results[5]["outcome"], "waiting")
        self.assertEqual(results[6]["outcome"], "waiting")
        self.assertIn("plugin v3.5.0 is below the minimum plugin version 3.6.0", results[6]["reasons"])
        writes = [(m, path) for m, path, _ in gh.writes]
        self.assertEqual(
            writes,
            [
                ("DELETE", f"/repos/{DOCS}/issues/1/labels/awaits-cli-release"),
                ("POST", f"/repos/{DOCS}/issues/1/comments"),
                ("DELETE", f"/repos/{DOCS}/issues/2/labels/awaits-plugin-release"),
                ("POST", f"/repos/{DOCS}/issues/2/comments"),
                ("PUT", f"/repos/{DOCS}/pulls/3/merge"),
                ("PUT", f"/repos/{DOCS}/pulls/4/merge"),
            ],
        )
        comment = gh.writes[1][2]["body"]
        self.assertIn("Actual CLI v0.17.0 carries actual-cli #960", comment)
        self.assertIn("still waits for a plugin release (actual-plugin #93 isn't merged)", comment)
        dry = FakeGitHub(cli_prs={960: MERGED_960}, plugin_prs={93: OPEN_995}, contains={"c960"})
        dry.pulls = gh.pulls[:1]
        self.assertEqual(job.merge_waiting(dry, DOCS, "v0.17.0", True, "v3.5.0")[0]["outcome"], "would remove awaits-cli-release")
        self.assertEqual(dry.writes, [])

    def test_failed_merge_comments_once_per_head(self):
        gh = FakeGitHub(merge_error="Repository rule violations found")
        gh.pulls = [pull(7, "Minimum CLI version: 0.17.0", sha="abc")]
        results = job.merge_waiting(gh, DOCS, "v0.17.0")
        self.assertEqual(results[0]["outcome"], "not merged")
        comments = [w for w in gh.writes if w[0] == "POST"]
        self.assertEqual(len(comments), 1)
        self.assertIn("<!-- cli-release-job: abc -->", comments[0][2]["body"])
        self.assertIn("v0.17.0 reaches the minimum CLI version 0.17.0", comments[0][2]["body"])
        self.assertNotIn("Repository rule violations found;", comments[0][2]["body"])
        gh2 = FakeGitHub(merge_error="Repository rule violations found", comments={7: [{"body": comments[0][2]["body"]}]})
        gh2.pulls = gh.pulls
        job.merge_waiting(gh2, DOCS, "v0.17.0")
        self.assertEqual([w for w in gh2.writes if w[0] == "POST"], [])

    def test_failed_comment_leaves_the_other_pulls_processed(self):
        gh = FakeGitHub(merge_error="Repository rule violations found", comment_error="Resource not accessible by integration")
        gh.pulls = [pull(7, "Minimum CLI version: 0.17.0", sha="a7"), pull(8, "Minimum CLI version: 0.16.0", sha="a8")]
        results = {r["number"]: r for r in job.merge_waiting(gh, DOCS, "v0.17.0")}
        self.assertEqual([w[1] for w in gh.writes if w[0] == "PUT"], [f"/repos/{DOCS}/pulls/7/merge", f"/repos/{DOCS}/pulls/8/merge"])
        for number in (7, 8):
            self.assertEqual(results[number]["outcome"], "not merged")
            self.assertEqual(results[number]["reasons"][-1], "couldn't comment: Resource not accessible by integration")

    def test_dry_run_writes_nothing(self):
        gh = FakeGitHub()
        gh.pulls = [pull(8, "Minimum CLI version: 0.16.0")]
        results = job.merge_waiting(gh, DOCS, "v0.17.0", dry_run=True)
        self.assertEqual(results[0]["outcome"], "would merge")
        self.assertEqual(gh.writes, [])

    def test_summary_table(self):
        table = job.summary_table("v0.17.0", [{"number": 1, "title": "a|b", "outcome": "merged", "reasons": ["x|y"]}])
        self.assertIn("| #1 a/b | merged | x\\|y |", table)


class FindTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "snippets").mkdir()
        (self.root / "snippets" / "cli-version.mdx").write_text('export const cliVersion = "0.16.0";\n')

    def tearDown(self):
        self.tmp.cleanup()

    def test_new_release_is_needed(self):
        out = job.find(FakeGitHub(), DOCS, self.root, None, False)
        self.assertEqual((out["tag"], out["needed"], out["branch"], out["date"]), ("v0.17.0", "true", "cli-release/v0.17.0", "2026-11-30"))

    def test_open_pull_request_stops_a_second(self):
        gh = FakeGitHub()
        gh.pulls = [{"head_ref": "cli-release/v0.17.0", "html_url": "https://github.com/x/pull/9"}]
        out = job.find(gh, DOCS, self.root, None, False)
        self.assertEqual((out["needed"], out["existing_pr"]), ("false", "https://github.com/x/pull/9"))

    def test_documented_release_is_not_needed_unless_forced(self):
        gh = FakeGitHub()
        self.assertEqual(job.find(gh, DOCS, self.root, "v0.16.0", False)["needed"], "false")
        forced = job.find(gh, DOCS, self.root, "v0.16.0", True)
        self.assertEqual((forced["needed"], forced["latest_tag"]), ("true", "v0.17.0"))


if __name__ == "__main__":
    unittest.main()
