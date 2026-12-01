# Contributing to docs.actual.ai

This repository is the source of docs.actual.ai, the Mintlify site for the Actual.AI Plugin (the Actual CLI and the plugin for Claude Code and Codex). Pages are MDX files; `docs.json` holds the navigation, theme and links. Mintlify deploys `main` on every push.

## Rules for every page

- **Released only.** A page describes the latest Actual CLI release and the plugin as it installs from actual-plugin `main`. Nothing unreleased goes on the site, and no page carries a roadmap.
- **Names.** The Actual.AI Plugin is the whole product; the Actual CLI is the `actual` command; the plugin is what installs in Claude Code and Codex; the skill is the `/actual` skill. Install commands, the plugin id `actual`, the marketplace id `actual-ai` and the repository `actual-software/actual-plugin` stay as written. In Claude Code the plugin's command and skills take the plugin id as a prefix, as in `/actual:override` and `/actual:adr-draft`.
- **Voice.** Second person, active voice, sentence-case headings, one paragraph per line, code identifiers in backticks.
- **Maintainer material** (distribution, release signing, local development) stays on GitHub in the product repositories.

## Generated files

The release job (`.github/workflows/cli-release.yml`) owns these, through `scripts/cli_reference.py`:

- `cli/overview.mdx` and each `cli/<command>.mdx`, regenerated from the release's `--help` text. Write by hand only below the line `{/* Hand-written below this line. The release job keeps it. */}`; the job rewrites everything above it.
- The CLI reference tab's command groups in `docs.json`. A command a release adds lands in **Other commands**; move it into a group in `NAV_GROUPS` in `scripts/cli_reference.py`.
- `snippets/cli-version.mdx`, the CLI version the pages describe.
- The `Actual CLI` entries in `resources/changelog.mdx`, taken from the release's section of the CLI's `CHANGELOG.md`.

`cli/configuration-keys.mdx` and `cli/environment-variables.mdx` are written by hand, since the help text doesn't list them.

## A change that isn't released yet

A docs pull request for an Actual CLI change is opened and reviewed beside the CLI pull request, then waits for a release. Give it the `awaits-cli-release` label and name what it waits for in its description, one condition per line:

```text
CLI pull request: https://github.com/actual-software/actual-cli/pull/123
Minimum CLI version: 0.17.0
```

Every six hours the release job checks each open pull request with that label against the latest Actual CLI release. Once the release carries every CLI pull request named (its merge commit is in the release tag) and reaches the minimum version named, the job merges the docs pull request with a merge commit. It needs the approval `main` requires, given to the latest commit; when the job can't merge, it comments once per commit saying why. A labelled pull request that names neither line waits until someone adds one.

A plugin change's docs pull request merges once the plugin pull request has, because the plugin installs from actual-plugin `main`. When the change needs a newer Actual CLI than the latest release, give its docs pull request the label and a `Minimum CLI version:` line.

## Checks

CI runs on every pull request: `mint validate` (the build), `mint broken-links`, `mint a11y` (colour contrast and alt text) and the release job's unit tests. To run them locally:

```bash
npm install --global mint@4.3.88
mint dev            # preview at http://localhost:3000
mint validate
mint broken-links
mint a11y
python3 -m unittest discover -s scripts/tests
```
