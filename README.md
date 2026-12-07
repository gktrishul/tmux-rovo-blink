# Rovo Blink for tmux

Blink the tmux window tab and pane title when Rovo waits for tool approval or finishes a reply. Click a pane body or title to clear that pane's alert, or click a window tab to clear all alerts in that window. Clearing an alert does not grant tool approval.

## Install

You need tmux 3.3 or later, Rovo CLI with lifecycle hooks, and a terminal that supports mouse reporting for click-to-clear. The plugin itself uses only `sh`, tmux, and standard shell utilities.

Enable the status bar and pane titles in the tmux configuration you normally load (typically `~/.tmux.conf`). Enable the mouse if you want to clear alerts by clicking:

```tmux
set -g status on
set -g pane-border-status bottom  # top also works
set -g mouse on
```

### With TPM (recommended)

With [Tmux Plugin Manager (TPM)](https://github.com/tmux-plugins/tpm) already installed, add this after your theme's plugin declaration and before the final TPM `run` line:

```tmux
set -g @plugin 'gktrishul/tmux-rovo-blink'
```

Reload with `tmux source-file ~/.tmux.conf`, then press your tmux prefix followed by uppercase `I`. TPM installs and loads the plugin. Its usual install directory is `~/.tmux/plugins/tmux-rovo-blink`; use the actual location in the hook commands below if you use XDG paths or a custom TPM directory.

### Manually (without TPM)

Clone the repository (or extract the release ZIP's `tmux-rovo-blink` directory to the same location):

```sh
mkdir -p ~/.tmux/plugins
git clone https://github.com/gktrishul/tmux-rovo-blink.git ~/.tmux/plugins/tmux-rovo-blink
```

Add this after your theme has loaded, then reload your tmux configuration:

```tmux
run-shell '~/.tmux/plugins/tmux-rovo-blink/rovo-blink.tmux'
```

If your extraction tool dropped Unix permissions, run `chmod +x ~/.tmux/plugins/tmux-rovo-blink/rovo-blink.tmux` before reloading.

## Connect Rovo's lifecycle hooks

In `~/.rovo/config.yml`, add these commands under `eventHooks.events`. Replace `/absolute/path/to/tmux-rovo-blink` with your actual install directory, and keep the path quoted. If you already have hooks, append each command to the matching event's `commands` list instead of adding a second `eventHooks` key or replacing your existing commands.

```yaml
eventHooks:
  events:
    - name: on_tool_permission
      commands:
        - command: sh '/absolute/path/to/tmux-rovo-blink/notify.sh' waiting
    - name: on_complete
      commands:
        - command: sh '/absolute/path/to/tmux-rovo-blink/notify.sh' done
    - name: on_user_prompt
      commands:
        - command: sh '/absolute/path/to/tmux-rovo-blink/notify.sh' clear
    - name: on_session_end
      commands:
        - command: sh '/absolute/path/to/tmux-rovo-blink/notify.sh' clear
```

Start a fresh Rovo session **inside tmux** so it loads the hooks. Reloading tmux alone does not reload hooks in a running Rovo session. The hook script is a no-op outside tmux; it does not read prompt text or send anything over the network.

## Configure

Set overrides in your own tmux config, before the TPM or manual loader. You don't need to edit files in the plugin directory.

| Option | Default | When it applies |
| --- | --- | --- |
| `@rovo-blink-waiting-style` | `reverse` | Rovo is waiting for tool approval |
| `@rovo-blink-done-style` | `reverse` | Rovo finished a reply |

```tmux
set -g @rovo-blink-waiting-style 'fg=black,bg=yellow,bold'
set -g @rovo-blink-done-style 'fg=white,bg=green,bold'
```

Reload your tmux config to apply changes. To restore a default on a running server, remove the override from your config, run `tmux set-option -gu @rovo-blink-waiting-style` (or use the `done` option), then reload. The unhighlighted phase retains your theme. If both events are pending in the same window, its tab uses the waiting style; each pane uses its own style.

**Upgrading from v0.1.0:** Replace the old shared `@rovo-blink-style` option with both options above. For manual installs, replace the old `source-file` line with the `run-shell` line from the installation instructions. If you customized `rovo-blink.conf` directly, move those values into your own tmux config before updating. Existing Rovo hook paths still work.

## Verify and troubleshoot

1. In a tmux pane, run `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' waiting`. The tab and pane title should blink. Click to clear the alert, or run the same command with `clear` instead of `waiting`.
2. If the manual test works, try a harmless command that requires approval under your Rovo permission settings in a fresh Rovo session. The tab should blink while approval is pending. You can deny the request after checking the alert.

- **No blink in the manual test:** Run `tmux show-options -gqv @rovo_blink_loaded` inside the affected session. It should print `1`. If not, check the plugin path, executable bit, and reload step. If only one indicator is visible, check `status` and `pane-border-status`, and make sure the plugin loads after your theme.
- **Manual test works but Rovo doesn't blink:** Check the hook path, event name, and argument in the config Rovo is using. Retry from a fresh Rovo session inside tmux. The plugin responds to configured Rovo events, not arbitrary terminal prompts.
- **Clicking doesn't clear the alert:** Check `mouse on`, terminal mouse support, and whether a theme or another plugin rebinds `MouseDown1Pane`, `MouseDown1Border`, or `MouseDown1Status`. Rovo Blink replaces these root bindings and retains their usual select, switch, and pane-click forwarding actions.
- **Theme interactions:** The plugin sets `status-interval 1` for the blink and wraps the global window tab and pane border formats. Themes that render their own tabs or override formats per window may need separate integration.

## Update or uninstall

With TPM, use your prefix followed by uppercase `U` to update. For a manual install, update the checkout or replace the extracted directory in place. Reload your tmux config afterwards.

To uninstall, remove the `@plugin` declaration or manual `run-shell` line, plus the four hook commands you added. TPM users can run prefix + `Alt-u` to remove unused plugin files. Restart Rovo to drop the hooks. After saving your work, start a fresh tmux server to restore bindings and formats from your configuration; reloading alone does not undo changes made by the plugin.

## Develop and build

The layout follows the [TPM plugin guide](https://github.com/tmux-plugins/tpm/blob/master/docs/how_to_create_plugin.md):

| Path | Purpose |
| --- | --- |
| `rovo-blink.tmux` | Executable TPM and manual-load entry point |
| `rovo-blink.conf` | Default option values |
| `notify.sh` | Stable entry point for Rovo hooks |
| `scripts/` | Internal tmux configuration and hook implementation |
| `tests/` | Tests using a private tmux server and a PTY client |

With `make`, Python 3, and tmux installed, run `make test` for shell syntax and integration checks. Run `make zip` (or `make`) to run the tests and build `dist/tmux-rovo-blink.zip`. The archive contains only installation files and preserves the TPM entry point's executable bit. Tests do not touch your running tmux or Rovo sessions.

GitHub Actions runs `make zip` on pull requests and pushes to `main`. Download the ZIP from a successful run's artifacts to install without cloning.

## License

Rovo Blink is licensed under the [Apache License 2.0](LICENSE).
