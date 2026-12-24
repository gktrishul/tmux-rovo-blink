# Changelog

Notable changes are recorded here. Published builds are available on [GitHub Releases](https://github.com/gktrishul/tmux-rovo-blink/releases).

## Unreleased

### Added

- Open a tmux-wide inbox or jump to the next unseen Rovo alert with configurable prefix shortcuts. Acknowledging an approval request silences its blink without removing it from the inbox.
- Optionally show approval and unread reply counts in your existing status bar.
- Choose steady highlights instead of blinking without forcing a one-second status refresh.

## v0.3.0

### Added

- Sync Rovo chat titles from terminal title changes. Split windows keep their names; single-pane windows use the chat name as their tab title. The manual `notify.sh title` command follows the same targeting rule. Set `@rovo-blink-sync-titles` to `off` to disable automatic renaming without disabling manual renames or alerts.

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
