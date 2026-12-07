# Changelog

Notable changes are recorded here. Published builds are available on [GitHub Releases](https://github.com/gktrishul/tmux-rovo-blink/releases).

## Unreleased

## v0.2.0

### Added

- Separate styles for tool-approval and completion alerts. If both alerts are pending in a window, its tab uses the approval style.
- GitHub Actions builds and tests the install ZIP, and creates a draft GitHub Release from the matching changelog section when a version tag is pushed.
- Apache License 2.0, included in the install ZIP.

### Changed

- Custom styles set in your own tmux config survive plugin reloads.
- Updated installation and troubleshooting instructions for TPM and manual users.
- Removed Bitbucket Pipelines in favor of GitHub Actions.

### Upgrading from v0.1.0

- Replace `@rovo-blink-style` with `@rovo-blink-waiting-style` and `@rovo-blink-done-style` in your own tmux config.
- For manual installs, replace the old `source-file` line with the `run-shell` line in the [installation instructions](https://github.com/gktrishul/tmux-rovo-blink#manually-without-tpm).
- Reload your tmux config. Existing Rovo hook paths still work.

## v0.1.0

- Initial release: blink the tmux window tab and pane title for Rovo approval and completion events, and clear alerts with a click.
