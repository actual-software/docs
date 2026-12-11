# Contributing to docs.actual.ai

This repository is the source of [docs.actual.ai](https://docs.actual.ai), the documentation for the Actual.AI Plugin (the Actual CLI and the plugin for Claude Code and Codex). Pages are MDX files, `docs.json` holds the navigation, theme and links, and Mintlify publishes `main` to the site after every merge. This guide covers the pull request flow, the checks to run, the site's writing conventions and how a change reaches `main`.

## Issues and pull requests

- A small fix, such as a typo, a broken link or a wrong flag, can go straight to a pull request.
- For a new page or a rewrite of an existing one, open an issue first that describes the change, so a maintainer can confirm it fits the site before you write it.
- A bug in the CLI or the plugin belongs in the [Actual CLI issue tracker](https://github.com/actual-software/actual-cli/issues/new/choose). This repository documents the product; it doesn't change it.

## Pull request flow

1. Fork this repository and clone your fork.
2. Create a branch from `main` named for the change, such as `fix-install-typo`.
3. Edit the pages and preview them with `mint dev`, as the [README](README.md#local-preview) shows.
4. Run the [local checks](#local-checks).
5. Commit with a signature GitHub can verify (see [Review and merge](#review-and-merge)), then push the branch to your fork.
6. Open a pull request against `main` and fill in the template.

## Local checks

CI runs these checks on every pull request, and none of them needs a Mintlify account:

```bash
npm install --global mint@4.3.88
mint validate                                    # builds the site
mint broken-links                                # links between pages
mint a11y                                        # colour contrast and alt text
python3 -m unittest discover -s scripts/tests    # only when you change scripts/
```

`mint broken-links --check-anchors` also checks links to a section of a page, such as `/install-cli#updates-by-install-method`. CI doesn't run it, so run it yourself when you add or rename a heading.

## Previews

For each pull request into `main`, Mintlify's GitHub app builds a preview of the whole site from the branch and comments a link that opens at a page the pull request changed. The preview rebuilds on every push and reports a `Mintlify Deployment` check, so reviewers see navigation, components and links the way readers will.

A preview runs the pull request's MDX and scripts. For a pull request from a fork, Mintlify waits for a maintainer to approve the build and shows a `Mintlify Preview (fork)` check as needing action until then. GitHub can hold CI on a first contribution in the same way, until a maintainer approves the run.

## Writing conventions

- **Released software only.** A page describes the latest Actual CLI release and the plugin release people install. Nothing unreleased goes on the site, and no page carries a roadmap. A change that documents an upcoming CLI or plugin release waits for it, as [Changes that wait for a release](#changes-that-wait-for-a-release) describes.
- **Names.** The Actual.AI Plugin is the whole product; the Actual CLI is the `actual` command; the plugin is what installs in Claude Code and Codex; the skill is the `/actual` skill. Install commands, the plugin id `actual`, the marketplace id `actual-ai` and the repository `actual-software/actual-plugin` stay as written. In Claude Code the plugin's command and skills take the plugin id as a prefix, as in `/actual:override` and `/actual:adr-draft`.
- **Voice.** Second person, active voice, sentence-case headings, one paragraph per line and code identifiers in backticks.
- **Pages.** Each page is MDX with a `title` and a `description` in its frontmatter, and a new page needs an entry in `docs.json`. Links between pages use root-relative paths, such as `/install-cli#updates-by-install-method`.
- **MDX syntax.** MDX is strict: put any `<`, `>`, `{` or `}` in prose inside backticks, and write comments as `{/* ... */}`.
- **Flags.** Write a command-line flag as a code span, in headings too. Outside code, Mintlify turns `--` into an em dash.
- **Accuracy.** Check every command, flag, default and version against the released Actual CLI (`actual <command> --help`) and the plugin release people install (actual-plugin `main` only for a change that waits under `awaits-plugin-release`).
- **Scope.** Maintainer material, such as distribution, release signing and local development of the CLI, stays in the product repositories.

[AGENTS.md](AGENTS.md) gives coding agents the same rules in short form.

## Generated files

The release job (`.github/workflows/cli-release.yml`) owns these, through `scripts/cli_reference.py`:

- `cli/overview.mdx` and each `cli/<command>.mdx`, regenerated from the release's `--help` text. Write by hand only below the line `{/* Hand-written below this line. The release job keeps it. */}`; the job rewrites everything above it.
- The CLI reference tab's command groups in `docs.json`. A command a release adds lands in **Other commands**; move it into a group in `NAV_GROUPS` in `scripts/cli_reference.py`.
- `snippets/cli-version.mdx`, the CLI version the pages describe.
- The `Actual CLI` entries in `resources/changelog.mdx`, taken from the release's section of the CLI's `CHANGELOG.md`.

`cli/configuration-keys.mdx` and `cli/environment-variables.mdx` are written by hand, since the help text doesn't list them. A wrong description in a generated part comes from the CLI's help text, so fix it in the Actual CLI repository; the next release brings the fix here.

## Changes that wait for a release

The site describes only released behavior, so a docs pull request for an Actual CLI or plugin change can be opened and reviewed beside the product pull request, then wait for the release that ships it. Label it for each release it waits for, and name what it waits for in its description, one condition per line:

| Waits for | Label | Lines |
|---|---|---|
| An Actual CLI release | `awaits-cli-release` | `CLI pull request: https://github.com/actual-software/actual-cli/pull/123`<br />`Minimum CLI version: 0.17.0` |
| A plugin release | `awaits-plugin-release` | `Plugin pull request: https://github.com/actual-software/actual-plugin/pull/45`<br />`Minimum plugin version: 3.5.0` |

A pull request that needs both, such as a plugin change that needs a newer CLI, takes both labels and both sets of lines. Whoever opens the pull request, a person or a coding agent, adds the labels; a contributor who can't add labels asks a maintainer.

Every six hours the release job checks each open pull request with either label against the latest Actual CLI release and the latest plugin release. A release meets a label's lines once it carries every pull request named (its merge commit is in the release tag) and reaches the minimum version named.

- **Every label met:** the job merges the docs pull request with a merge commit. It needs the approval `main` requires, given to the latest commit; when it can't merge, it comments once per commit saying why.
- **One label met, the other not:** the job removes the met label and comments, so the pull request waits only for the other release.
- **Neither met, or a draft:** it keeps waiting. A labelled pull request that names none of that label's lines waits until someone adds one.

The plugin installs the release its marketplace names, not actual-plugin `main`. A plugin release reaches people once a second pull request moves the marketplace to it, shortly after the GitHub Release this job checks.

## Review and merge

`main` takes changes only through pull requests, under these rules:

- A pull request needs one approving review from someone other than the person who pushed its latest commit. A new push dismisses earlier approvals, so the approval covers the final version.
- `main` accepts only commits with a verified signature, so sign each commit with an SSH, GPG or S/MIME key, as GitHub's guide to [signing commits](https://docs.github.com/en/authentication/managing-commit-signature-verification/signing-commits) shows. GitHub marks each signed commit **Verified** in the pull request.
- Pull requests merge with a merge commit, so your commits reach `main` as you wrote them.
- After the merge, Mintlify publishes `main` to docs.actual.ai.
