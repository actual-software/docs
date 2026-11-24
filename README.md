# docs.actual.ai

Source of the documentation site for the Actual.AI Plugin: the Actual CLI and the plugin that checks a coding agent's plans and changes against a team's architecture decisions in Claude Code and Codex. The site is built with [Mintlify](https://mintlify.com), which deploys `main` on every push.

## Layout

| Path | What it holds |
| --- | --- |
| `docs.json` | Navigation, theme, logos and links |
| `index.mdx`, `quickstart.mdx`, `install-*.mdx`, `sign-in.mdx`, `concepts/`, `guides/` | The Documentation tab |
| `cli/` | The CLI reference, generated from each release's help text, plus two hand-written pages |
| `plugin/` | The plugin reference |
| `resources/` | Troubleshooting, privacy and the changelog |
| `snippets/cli-version.mdx` | The Actual CLI version the pages describe |
| `scripts/` | The release job's generator and GitHub steps, with their tests |
| `.github/workflows/` | CI (`ci.yml`) and the release job (`cli-release.yml`) |

## Preview

```bash
npm install --global mint@4.3.88
mint dev
```

The preview runs at http://localhost:3000.

## Release job

`.github/workflows/cli-release.yml` runs every six hours and on demand. When actual-cli publishes a release, it regenerates the CLI reference from the release's help text, adds the release's changelog section to the Changelog page and opens one pull request for review. Each run also merges the open pull requests labelled `awaits-cli-release` whose conditions the latest release meets. `CONTRIBUTING.md` describes both.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).
