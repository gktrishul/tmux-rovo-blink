#!/bin/sh
# TPM entry point; also usable with run-shell for manual installations.
set -eu
plugin_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmux set-option -g @rovo_blink_notify_path "$plugin_dir/notify.sh"
exec tmux source-file "$plugin_dir/rovo-blink.conf" "$plugin_dir/scripts/rovo-blink-core.conf"
