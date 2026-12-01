<p align="center">
  <a href="https://docs.actual.ai">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="logo/dark.png">
      <img src="logo/light.png" alt="Actual AI" width="240">
    </picture>
  </a>
</p>

<h1 align="center">Actual.AI Plugin documentation</h1>

<p align="center"><strong>Align coding agents with your architecture decisions</strong></p>

<p align="center">
  <a href="https://docs.actual.ai"><img src="https://img.shields.io/badge/docs-docs.actual.ai-047857?style=flat" alt="Docs"></a>
  <a href="https://github.com/actual-software/docs/actions/workflows/ci.yml"><img src="https://github.com/actual-software/docs/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/actual-software/docs?style=flat" alt="License"></a>
  <a href="https://github.com/actual-software/docs/stargazers"><img src="https://img.shields.io/github/stars/actual-software/docs?style=flat" alt="Stars"></a>
</p>

<p align="center">
  <a href="https://docs.actual.ai/quickstart">Quickstart</a> ·
  <a href="https://docs.actual.ai/cli/overview">CLI reference</a> ·
  <a href="https://docs.actual.ai/plugin/skills/actual">Plugin reference</a> ·
  <a href="https://docs.actual.ai/resources/changelog">Changelog</a> ·
  <a href="CONTRIBUTING.md">Contributing</a>
</p>

This repository is the source of [docs.actual.ai](https://docs.actual.ai), the documentation for the Actual.AI Plugin, which checks a coding agent's plans and changes against a team's architecture decisions. The Actual.AI Plugin is the [Actual CLI](https://github.com/actual-software/actual-cli) (the `actual` command) and the [plugin](https://github.com/actual-software/actual-plugin) that installs in Claude Code and Codex. The site is built with [Mintlify](https://mintlify.com), which publishes `main` after every merge.

## Local preview

The preview needs [Node.js](https://nodejs.org); CI uses version 22.

```bash
npm install --global mint@4.3.88
mint dev
```

`mint dev` serves the site at http://localhost:3000 and reloads a page when you save it.

## Repository layout

| Path | Contents |
| --- | --- |
| `docs.json` | Navigation, theme, logos and links |
| `index.mdx`, `quickstart.mdx`, `install-*.mdx`, `sign-in.mdx`, `concepts/`, `guides/` | The Documentation tab |
| `cli/` | The CLI reference, generated from each release's help text, plus two hand-written pages |
| `plugin/` | The plugin reference |
| `resources/` | Troubleshooting, privacy and the changelog |
| `snippets/cli-version.mdx` | The Actual CLI version the pages describe |
| `scripts/` | The release job's page generator and GitHub steps, with their tests |
| `.github/workflows/` | CI (`ci.yml`) and the release job (`cli-release.yml`) |

## Contributing

Fixes and new pages are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers the pull request flow, the checks to run before you open one and the site's writing conventions.

- If a page is wrong or unclear, [open an issue](https://github.com/actual-software/docs/issues/new) in this repository or send a pull request with the fix.
- Bugs in the CLI or the plugin go to the [Actual CLI issue tracker](https://github.com/actual-software/actual-cli/issues/new/choose), which is also where the site's Support link leads.
- The hand-written guides and concepts pages are the easiest place for a first change. Most of `cli/` is generated from the CLI's help text, so a fix to a command's description usually belongs in the Actual CLI repository.

## License

[MIT](LICENSE)
