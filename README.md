# Rovo Blink for tmux

Blink the tmux window tab and pane title when Rovo finishes a reply or waits for tool approval. Clicking the pane body or title clears that pane's alert; clicking a window tab clears all alerts in that window. Clicking does not approve any tool call.

## 1. Install the tmux plugin

Requirements: tmux 3.3 or later (tested on 3.7c), Rovo CLI with lifecycle hooks, and a terminal that supports tmux mouse reporting. No additional runtime packages are required.

### With TPM

Once this directory is hosted in a Git repository, add the following **after your theme's plugin declaration** and before the final TPM `run` line in `~/.tmux.conf`. Replace `OWNER` with the account or organization hosting the repository:

```tmux
set -g @plugin 'OWNER/tmux-rovo-blink'
```

Reload `~/.tmux.conf`, then press your tmux prefix followed by `I` to install. If you already have the plugin files, you can copy the entire directory into TPM's plugin directory as `tmux-rovo-blink`, then use the same declaration to load the local copy. TPM executes `rovo-blink.tmux`; ensure it is executable (`chmod +x rovo-blink.tmux`) if your copy method dropped file permissions.

### Manually (no TPM required)

Copy the plugin directory to `~/.tmux/plugins/tmux-rovo-blink`, then add this line **after** your theme and other plugins:

```tmux
run-shell '~/.tmux/plugins/tmux-rovo-blink/rovo-blink.tmux'
```

For either installation method, make sure these settings are enabled in `~/.tmux.conf`:

```tmux
set -g mouse on
set -g status on
set -g pane-border-status bottom  # top also works
```

## 2. Connect Rovo's lifecycle hooks

In `~/.rovo/config.yml`, under `eventHooks.events`, append the command below to the `commands` list for each matching event. Add an event entry only if it does not exist. Don't replace existing commands. Replace `/absolute/path/to/tmux-rovo-blink` with your actual plugin directory (quote it if it contains spaces).

| Event | Command |
| --- | --- |
| `on_tool_permission` | `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' waiting` |
| `on_complete` | `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' done` |
| `on_user_prompt` | `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' clear` |
| `on_session_end` | `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' clear` |

For example, the following is a minimal standalone hooks section. If you already have one, merge it instead of pasting a second `eventHooks:` key:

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

Reload the tmux configuration after installing the plugin, then start a fresh Rovo session inside tmux so it loads the hook configuration. Reloading tmux alone does not reload hooks in a running Rovo session.

### Verify the permission blink

1. To test tmux without Rovo, run `sh '/absolute/path/to/tmux-rovo-blink/notify.sh' waiting` in a tmux pane. The window tab and pane title should blink. Click the pane or tab to clear the alert.
2. To test the full flow without interrupting an existing Rovo session, open a separate tmux window and start Rovo there. Ask Rovo to run a harmless command that your permission rules require approval for, such as `printf '%s\n' rovo-blink-test`. Switch back to your original window and watch the test window's tab. You can deny the request after verifying the blink.

If the manual test works but **Permission Required** does not blink in an older Rovo session, test in a fresh session before changing any tmux settings. If the fresh session blinks, restart only the affected Rovo session. If neither Rovo session blinks, check that `on_tool_permission` points to `notify.sh` with the `waiting` argument in the config that Rovo is using.

## Customize the highlight

Edit the two lines in `rovo-blink.conf` in the plugin directory. Both default to `reverse` for the same appearance. For example, to make approval prompts yellow and completed replies green:

```tmux
set -g @rovo-blink-waiting-style 'fg=black,bg=yellow,bold'
set -g @rovo-blink-done-style 'fg=white,bg=green,bold'
```

Run `tmux source-file ~/.tmux.conf` to apply the changes. No tmux or Rovo restart is needed. The normal phase retains your theme. If both events are pending in the same window, its tab uses the approval style, while each pane uses its own style.

Upgrading from v0.1.0? The previous shared `@rovo-blink-style` is no longer used. Copy its value into both settings to keep your custom style. If you installed manually, replace the old `source-file` line in `~/.tmux.conf` with the `run-shell` line above.

## Develop and build

The layout follows the [TPM plugin template](https://github.com/tmux-plugins/tpm/blob/master/docs/how_to_create_plugin.md): the executable `rovo-blink.tmux` entry point stays at the root, and implementation files live in `scripts/`. The public settings (`rovo-blink.conf`) and Rovo hook entry point (`notify.sh`) stay at the root; integration tests live in `tests/`.

With `make`, Python 3, and tmux installed, run `make test` to check shell syntax and exercise the plugin against an isolated tmux server and a PTY client. Run `make zip` (or just `make`) to run those tests and build `dist/tmux-rovo-blink.zip`. The archive contains only the installation files and preserves the TPM entry point's executable bit. Tests do not touch your running tmux or Rovo sessions.

When Bitbucket Pipelines is enabled, pull requests and pushes to `main` run `make zip`. Download `dist/tmux-rovo-blink.zip` from the successful run’s **Artifacts** tab and extract the `tmux-rovo-blink` directory to install the plugin manually.

## Compatibility and removal

- The plugin sets `status-interval 1` and replaces the stock root `MouseDown1Pane`, `MouseDown1Border`, and `MouseDown1Status` bindings while preserving their usual actions. If you have custom bindings for those mouse events, merge the clearing step into your own bindings.
- It wraps the global window tab and pane border formats. If your theme draws its own tabs or uses per-window formats, it may need separate integration.
- It listens to Rovo hooks, not arbitrary terminal input prompts. It does not read prompt text or send anything over the network.
- To uninstall, remove the plugin declaration or manual source line and the four added hook commands. Restart Rovo, and start a fresh tmux server once your work is saved to restore the previous bindings and options.
