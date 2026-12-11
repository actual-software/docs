# Instructions for coding agents

This repository is docs.actual.ai, the Mintlify site for the Actual.AI Plugin. Read `CONTRIBUTING.md` before changing a page: it sets the released-only rule, the product names, which files the release job generates and how a pull request waits for a CLI release.

- Pages are MDX with YAML frontmatter (`title`, `description`); `docs.json` holds the navigation. A new page needs a `docs.json` entry.
- MDX is strict: put any `<`, `>`, `{` or `}` in prose inside backticks, and use `{/* ... */}` for comments.
- Don't edit the generated part of `cli/<command>.mdx`, `cli/overview.mdx`, `snippets/cli-version.mdx` or the `Actual CLI` changelog entries; regenerate them with `scripts/cli_reference.py`.
- A pull request for an Actual CLI or plugin change that isn't released yet takes the `awaits-cli-release` label, the `awaits-plugin-release` label or both, with the matching `CLI pull request:`, `Minimum CLI version:`, `Plugin pull request:` and `Minimum plugin version:` lines in its description (`CONTRIBUTING.md`, *Changes that wait for a release*). Add them when you open it.
- Check every command, flag, default and version against the released Actual CLI (`actual <command> --help`) and the plugin release people install (actual-plugin `main` only for a change that waits under `awaits-plugin-release`).
- Before finishing, run `mint validate`, `mint broken-links` and `mint a11y` (mint 4.3.88), and `python3 -m unittest discover -s scripts/tests` when you change `scripts/`.
- If you can run shell commands, `mint instructions` prints Mintlify's current guidance for its CLI.
