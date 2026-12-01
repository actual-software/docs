import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cli_reference as ref  # noqa: E402

ONE_LINE_HELP = """\
Check an implementation plan against the selected `.actual/rules/`

Usage: actual plan-check [OPTIONS] [PLAN]...

Arguments:
  [PLAN]...  The plan to check. Omit to read from `--plan-file` or stdin

Options:
      --plan-file <PATH>         Read the plan from this file
      --runner <RUNNER>          Runner to use for the judge. Probed automatically when omitted [possible values: claude-cli, codex-cli]
      --max-rounds <MAX_ROUNDS>  How many times a rule may be denied [env: ACTUAL_PLAN_CHECK_MAX_ROUNDS=] [default: 3]
      --json                     Print the result as JSON, such as `{"status":"conforming"}` or `a|b`
  -h, --help                     Print help

Exit codes: 0 for conforming -- only a real conflict exits nonzero.
"""

LONG_HELP = """\
Explicitly override one or more rules, for a specific session

Refused unless run interactively from an ordinary terminal.

Usage: actual check-override [OPTIONS]

Options:
      --session <SESSION_ID>
          The session to override, as named in the deny message

      --via <HOW>
          How the user issued the override

          Possible values:
          - prompt: Typed `/actual-cli:override` as a message in the session
          - dialog: Chose an override in the dialog

          [default: prompt]

  -h, --help
          Print help (see a summary with '-h')
"""

GROUP_HELP = """\
Write and check ADRs in this repository

Usage: actual adr <COMMAND>

Commands:
  new    Write a decision into docs/adr/
  check  Check decision files
  help   Print this message or the help of the given subcommand(s)

Options:
  -h, --help  Print help

Local commands (new, check) need no sign-in.
"""

ROOT_HELP = """\
Align coding agents with your architecture decisions

Usage: actual <COMMAND>

Commands:
  plan-check      Check an implementation plan
  check-override  Override a denied rule [aliases: plan-check-override]
  adr             Write and check ADRs in this repository
  brand-new       A command no nav group lists yet
  help            Print this message or the help of the given subcommand(s)

Options:
  -h, --help     Print help
  -V, --version  Print version
"""

CHANGELOG = """\
# Changelog

## [Unreleased]

### Added
- Something not released yet

## [0.16.0] - 2026-11-23

### Added
- `adr new` writes a decision. See [docs/ADR_COMMANDS.md](docs/ADR_COMMANDS.md#new) and <https://example.com>
- A brace { outside code

## [0.15.0] - 2026-11-19

### Fixed
- A fix
"""


def fake_tree() -> ref.Command:
    root = ref.Command(path=[], help=ref.parse_help(ROOT_HELP))
    plan = ref.Command(path=["plan-check"], help=ref.parse_help(ONE_LINE_HELP))
    override = ref.Command(path=["check-override"], help=ref.parse_help(LONG_HELP), aliases=["plan-check-override"])
    adr = ref.Command(path=["adr"], help=ref.parse_help(GROUP_HELP))
    adr.children = [
        ref.Command(path=["adr", "new"], help=ref.parse_help("Write a decision\n\nUsage: actual adr new <TITLE>\n")),
        ref.Command(path=["adr", "check"], help=ref.parse_help("Check decision files\n\nUsage: actual adr check\n")),
    ]
    brand_new = ref.Command(path=["brand-new"], help=ref.parse_help("A new one\n\nUsage: actual brand-new\n"))
    root.children = [plan, override, adr, brand_new]
    return root


class ParseHelpTests(unittest.TestCase):
    def test_one_line_layout(self):
        parsed = ref.parse_help(ONE_LINE_HELP)
        self.assertEqual(parsed.usage, "actual plan-check [OPTIONS] [PLAN]...")
        self.assertEqual(parsed.about, ["Check an implementation plan against the selected `.actual/rules/`"])
        options = {e.spec: e for e in parsed.entries("Options")}
        self.assertEqual(options["--max-rounds <MAX_ROUNDS>"].default, "3")
        self.assertEqual(options["--max-rounds <MAX_ROUNDS>"].env, "ACTUAL_PLAN_CHECK_MAX_ROUNDS")
        self.assertEqual(options["--max-rounds <MAX_ROUNDS>"].text, "How many times a rule may be denied")
        self.assertEqual([v for v, _ in options["--runner <RUNNER>"].values], ["claude-cli", "codex-cli"])
        self.assertEqual(parsed.entries("Arguments")[0].spec, "[PLAN]...")
        self.assertEqual(parsed.notes, ["Exit codes: 0 for conforming -- only a real conflict exits nonzero."])

    def test_long_layout(self):
        parsed = ref.parse_help(LONG_HELP)
        self.assertEqual(len(parsed.about), 2)
        options = {e.spec: e for e in parsed.entries("Options")}
        via = options["--via <HOW>"]
        self.assertEqual(via.text, "How the user issued the override")
        self.assertEqual(via.default, "prompt")
        self.assertEqual(via.values[0], ("prompt", "Typed `/actual-cli:override` as a message in the session"))
        self.assertEqual(options["--session <SESSION_ID>"].text, "The session to override, as named in the deny message")

    def test_commands_and_aliases(self):
        parsed = ref.parse_help(ROOT_HELP)
        commands = {e.spec: e for e in parsed.entries("Commands")}
        self.assertEqual(commands["check-override"].aliases, ["plan-check-override"])
        self.assertEqual(commands["check-override"].text, "Override a denied rule")


class MdxTests(unittest.TestCase):
    def test_preserves_plain_flags_from_smart_typography(self):
        self.assertEqual(
            ref.mdx_text("create --file and --all; -x; --repo for --push. `--json`"),
            "create `--file` and `--all`; `-x`; `--repo` for `--push`. `--json`",
        )

    def test_preserves_flags_in_tables_and_existing_code_spans(self):
        self.assertEqual(
            ref.mdx_text("--push | `--repo` | ``--file `name` ``", table=True),
            r"`--push` \| `--repo` \| ``--file `name` ``",
        )

    def test_flag_boundaries_and_punctuation(self):
        self.assertEqual(
            ref.mdx_text("('--dry-run'), --key=value; -V. non-flag path/--file -- separator -1"),
            "('`--dry-run`'), `--key`=value; `-V`. non-flag path/--file -- separator -1",
        )

    def test_escapes_plain_text_and_keeps_code(self):
        self.assertEqual(ref.mdx_text("a {b} <c> `{d} <e>`"), "a \\{b\\} \\<c\\> `{d} <e>`")

    def test_table_pipes(self):
        self.assertEqual(ref.mdx_text("x | y `a|b`", table=True), "x \\| y `a\\|b`")


class PageTests(unittest.TestCase):
    def test_single_command_page(self):
        page = ref.render_command_page(fake_tree().children[0], "0.16.0", None)
        self.assertIn('title: "actual plan-check"', page)
        self.assertIn('description: "Check an implementation plan against the selected .actual/rules/"', page)
        self.assertIn("| `--max-rounds <MAX_ROUNDS>` | `3` | How many times a rule may be denied. Also set by `ACTUAL_PLAN_CHECK_MAX_ROUNDS`. |", page)
        self.assertIn("Probed automatically when omitted. One of `claude-cli`, `codex-cli`.", page)
        self.assertIn('`{"status":"conforming"}`', page)
        self.assertIn("`a\\|b`", page)
        self.assertIn("## Exit codes", page)
        self.assertNotIn("--help", page)
        self.assertTrue(page.rstrip().endswith(ref.HAND_MARKER))

    def test_alias_and_long_help(self):
        page = ref.render_command_page(fake_tree().children[1], "0.16.0", None)
        self.assertIn("Also runs as `actual plan-check-override`.", page)
        self.assertIn("Refused unless run interactively from an ordinary terminal.", page)
        self.assertIn("| `--via <HOW>` | `prompt` |", page)

    def test_group_page_anchors(self):
        page = ref.render_command_page(fake_tree().children[2], "0.16.0", None)
        self.assertIn("| [`actual adr new`](#actual-adr-new) | Write a decision |", page)
        self.assertIn("## actual adr check", page)
        self.assertIn("Local commands (new, check) need no sign-in.", page)

    def test_hand_written_text_survives(self):
        tree = fake_tree()
        first = ref.render_command_page(tree.children[0], "0.16.0", None)
        edited = first + "\n## Example\n\nKept by hand.\n"
        again = ref.render_command_page(tree.children[0], "0.17.0", ref.split_hand_written(edited))
        self.assertIn("Actual CLI v0.17.0", again)
        self.assertTrue(again.endswith("## Example\n\nKept by hand.\n"))


class FilesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        docs = {
            "name": "x",
            "navigation": {
                "tabs": [
                    {"tab": "Documentation", "groups": [{"group": "Get started", "pages": ["index"]}]},
                    {
                        "tab": "CLI reference",
                        "groups": [
                            {"group": "Overview", "pages": ["cli/overview"]},
                            {"group": "Checks", "pages": ["cli/gone"]},
                            {"group": "Configuration", "pages": ["cli/configuration-keys"]},
                        ],
                    },
                ]
            },
        }
        (self.root / "docs.json").write_text(json.dumps(docs, indent=2) + "\n")
        (self.root / "cli").mkdir()
        (self.root / "cli" / "gone.mdx").write_text(ref.GENERATED_NOTE % "v0.15.0" + "\n")
        (self.root / "cli" / "configuration-keys.mdx").write_text("hand-written page\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_write_reference(self):
        ref.write_reference(self.root, fake_tree(), "0.16.0", "2026-11-23")
        config = json.loads((self.root / "docs.json").read_text())
        self.assertEqual(config["navigation"]["tabs"][0]["groups"][0]["pages"], ["index"])
        groups = {g["group"]: g["pages"] for g in config["navigation"]["tabs"][1]["groups"]}
        self.assertEqual(groups["Checks"], ["cli/plan-check", "cli/check-override"])
        self.assertEqual(groups["Rules and decisions"], ["cli/adr"])
        self.assertEqual(groups["Other commands"], ["cli/brand-new"])
        self.assertEqual(groups["Configuration"], ["cli/configuration-keys"])
        self.assertEqual(list(groups)[-1], "Configuration")
        self.assertFalse((self.root / "cli" / "gone.mdx").exists())
        self.assertEqual((self.root / "cli" / "configuration-keys.mdx").read_text(), "hand-written page\n")
        overview = (self.root / "cli" / "overview.mdx").read_text()
        self.assertIn("[`actual brand-new`](/cli/brand-new)", overview)
        self.assertIn("released on 2026-11-23", overview)
        self.assertEqual(ref.read_documented_version(self.root), "0.16.0")


class ChangelogTests(unittest.TestCase):
    PAGE = "---\ntitle: Changelog\n---\n\nIntro.\n\n" + ref.CHANGELOG_MARKER + "\n"

    def test_sections_skip_unreleased(self):
        versions = [r.version for r in ref.changelog_sections(CHANGELOG)]
        self.assertEqual(versions, ["0.16.0", "0.15.0"])

    def test_backfill_then_only_newer(self):
        releases = ref.changelog_sections(CHANGELOG)
        page, added = ref.add_releases(self.PAGE, releases)
        self.assertEqual(added, ["0.16.0", "0.15.0"])
        self.assertLess(page.index("Actual CLI 0.16.0"), page.index("Actual CLI 0.15.0"))
        self.assertIn('<Update label="Actual CLI 0.16.0" description="2026-11-23" tags={["Actual CLI"]}>', page)
        self.assertIn("(https://github.com/actual-software/actual-cli/blob/v0.16.0/docs/ADR_COMMANDS.md#new)", page)
        self.assertIn("A brace \\{ outside code", page)
        self.assertIn("**Added**", page)
        self.assertNotIn("not released yet", page)
        again, added_again = ref.add_releases(page, releases)
        self.assertEqual(added_again, [])
        self.assertEqual(again, page)
        newer = ref.changelog_sections("## [0.17.0] - 2026-11-30\n\n### Added\n- New\n") + releases
        third, added_third = ref.add_releases(page, newer)
        self.assertEqual(added_third, ["0.17.0"])
        self.assertLess(third.index("Actual CLI 0.17.0"), third.index("Actual CLI 0.16.0"))

    def test_missing_marker_refuses(self):
        with self.assertRaises(SystemExit):
            ref.add_releases("no marker", ref.changelog_sections(CHANGELOG))


if __name__ == "__main__":
    unittest.main()
