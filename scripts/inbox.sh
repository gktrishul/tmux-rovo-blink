#!/bin/sh
# tmux-only attention inbox. Never send input to the selected pane.
set -eu
[ -n "${TMUX-}" ] || exit 0
socket=${TMUX%,*}
socket=${socket%,*}
[ -n "$socket" ] || exit 0
t() { tmux -S "$socket" "$@"; }

ack() {
    t if-shell -F -t "$1" '#{==:#{@rovo_blink_state},waiting}' \
        "set-option -pq -t $1 @rovo_blink_state waiting-seen" \
        "if-shell -F -t $1 '#{==:#{@rovo_blink_state},done}' 'set-option -pqu -t $1 @rovo_blink_state'" \
        >/dev/null 2>&1 || :
}

focus() {
    case $1 in
        %*) case ${1#%} in ''|*[!0-9]*) return 0 ;; esac ;;
        *) return 0 ;;
    esac
    # A stable pane ID still works after a move. switch-client also selects the
    # pane and can find it in another session on this server.
    t switch-client -c "$2" -t "$1" 2>/dev/null || return 0
    ack "$1"
}

alerts() {
    # Linked windows can appear more than once. Sort on a server-local sequence
    # number rather than clock time so events in the same second stay ordered.
    t list-panes -a -F '#{pane_id} #{@rovo_blink_state} #{@rovo_blink_order} #{@rovo_blink_time}' |
        awk -v unseen="$1" '
            $1 ~ /^%[0-9]+$/ && !seen[$1]++ {
                if ($2 == "waiting" || ($2 == "waiting-seen" && !unseen)) priority = 0
                else if ($2 == "done") priority = 1
                else next
                print priority, $3 + 0, $1, $2, $4 + 0
            }
        ' | sort -k1,1n -k2,2n -k3,3
}

case ${1-} in
    badge)
        t list-panes -a -F '#{pane_id} #{@rovo_blink_state}' 2>/dev/null | awk '
            $1 ~ /^%[0-9]+$/ && !seen[$1]++ {
                if ($2 == "waiting" || $2 == "waiting-seen") approvals++
                else if ($2 == "done") replies++
            }
            END {
                if (!approvals && !replies) exit
                printf "Rovo: "
                if (approvals) printf "%d approval%s", approvals, (approvals == 1 ? "" : "s")
                if (approvals && replies) printf " · "
                if (replies) printf "%d unread", replies
                print ""
            }
        '
        ;;
    ack-window)
        t list-panes -t "$2" -F '#{pane_id}' | while IFS= read -r pane; do
            ack "$pane"
        done
        ;;
    focus) focus "$2" "$3" ;;
    next)
        pane=$(alerts 1 | awk 'NR == 1 {print $3}')
        if [ -n "$pane" ]; then
            focus "$pane" "$2"
        else
            t display-message -c "$2" 'No new Rovo alerts'
        fi
        ;;
    inbox)
        client=$2
        page=${3:-0}
        rows=$(alerts 0)
        if [ -z "$rows" ]; then
            t display-message -c "$client" 'No Rovo alerts'
            exit 0
        fi
        height=$(t display-message -c "$client" -p '#{client_height}')
        case $height in ''|*[!0-9]*) height=24 ;; esac
        # Leave room for borders and both navigation entries.
        limit=$((height - 5))
        [ "$limit" -ge 1 ] || limit=1
        count=$(printf '%s\n' "$rows" | awk 'END {print NR}')
        last=$(((count - 1) / limit))
        [ "$page" -le "$last" ] || page=$last
        offset=$((page * limit))
        now=$(date +%s)
        set -- -c "$client" -T "Rovo inbox ($((page + 1))/$((last + 1)))" -x C -y C
        # Only IDs and integers from tmux are interpolated into menu commands.
        # Labels go in separate arguments and are escaped for tmux formats.
        runner="run-shell 'TMUX=#{q:socket_path},0,0 sh #{q:@rovo_blink_inbox_path}"
        if [ "$page" -gt 0 ]; then
            set -- "$@" 'Previous page' 'p' "$runner inbox #{q:client_name} $((page - 1))'"
        fi
        i=0
        while read -r priority order pane state stamp; do
            i=$((i + 1))
            [ "$i" -gt "$offset" ] || continue
            [ "$i" -le $((offset + limit)) ] || break
            detail=$(t display-message -pt "$pane" '#{session_name}:#{window_index}.#{pane_index}  #{?#{==:#{window_panes},1},#{window_name},#{pane_title}}' 2>/dev/null) || continue
            detail=$(printf '%s' "$detail" | LC_ALL=C tr '[:cntrl:]' ' ' | sed 's/#/##/g')
            case $state in
                waiting) label='Approval requested' ;;
                waiting-seen) label='Approval requested (seen)' ;;
                done) label='Unread reply' ;;
            esac
            age=$((now - stamp))
            if [ "$stamp" -eq 0 ]; then age='?';
            elif [ "$age" -lt 0 ]; then age='0s';
            elif [ "$age" -lt 60 ]; then age="${age}s";
            elif [ "$age" -lt 3600 ]; then age="$((age / 60))m";
            else age="$((age / 3600))h"; fi
            set -- "$@" "$label $age  $detail" '' "$runner focus $pane #{q:client_name}'"
        done <<EOF
$rows
EOF
        if [ "$page" -lt "$last" ]; then
            set -- "$@" 'Next page' 'n' "$runner inbox #{q:client_name} $((page + 1))'"
        fi
        t display-menu "$@"
        ;;
    *) exit 2 ;;
esac
