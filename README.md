# docs.actual.ai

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
