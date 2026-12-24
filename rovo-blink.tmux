#!/bin/sh
# TPM entry point; also usable with run-shell for manual installations.
set -eu
plugin_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
tmux set-option -g @rovo_blink_notify_path "$plugin_dir/notify.sh"
tmux set-option -g @rovo_blink_inbox_path "$plugin_dir/scripts/inbox.sh"
# Expanded on demand by themes; do not install a status segment globally.
tmux set-option -g @rovo-blink-badge '#(TMUX=#{q:socket_path},0,0 sh #{q:@rovo_blink_inbox_path} badge)'
tmux source-file "$plugin_dir/rovo-blink.conf" "$plugin_dir/scripts/rovo-blink-core.conf"

bind_if_free() {
    key=$(tmux show-options -gqv "$1")
    case $key in ''|off|*[!A-Za-z0-9_-]*) return ;; esac
    # The single-key form may omit bindings without a description.
    if ! tmux list-keys -T prefix | awk -v key="$key" '
        $1 == "bind-key" {
            for (i = 2; i < NF; i++)
                if ($i == "-T" && $(i+1) == "prefix" && $(i+2) == key) found = 1
        }
        END { exit !found }
    '; then
        tmux bind-key -T prefix "$key" run-shell \
            'TMUX=#{q:socket_path},0,0 sh #{q:@rovo_blink_inbox_path} '"$2"' #{q:client_name}'
    fi
}
bind_if_free @rovo-blink-inbox-key inbox
bind_if_free @rovo-blink-next-key next
