#!/bin/sh
# Rovo event hook. Stdin is not read.
case ${1-} in
    waiting|done|clear|title|sync-title) ;;
    *) exit 2 ;;
esac

# Use the originating server, not the default tmux socket.
[ -n "${TMUX-}" ] && [ -n "${TMUX_PANE-}" ] || exit 0
socket=${TMUX%,*}
socket=${socket%,*}
[ -n "$socket" ] || exit 0
case $TMUX_PANE in
    %*) pane_number=${TMUX_PANE#%} ;;
    *) exit 0 ;;
esac
case $pane_number in
    ''|*[!0-9]*) exit 0 ;;
esac

# A missing server or a pane closed during the hook is harmless.
if [ "$1" = title ] || [ "$1" = sync-title ]; then
    case $1 in
        title)
            [ "$#" -eq 2 ] || exit 2
            label=$2
            ;;
        sync-title)
            # tmux already applied the terminal title to the originating pane.
            # Only promote titles using the marker from Rovo's configured format.
            label=$(tmux -S "$socket" display-message -p -t "$TMUX_PANE" '#{pane_title}' 2>/dev/null) || exit 0
            case $label in
                'Rovo: '*) label=${label#'Rovo: '} ;;
                *) exit 0 ;;
            esac
            ;;
    esac
    # tmux expands title arguments as formats. Also avoid a trailing semicolon
    # being parsed as a command separator by appending an empty format.
    title=$(printf '%s' "$label" | LC_ALL=C tr '[:cntrl:]' ' ' | sed 's/#/##/g')
    case $title in
        *[!\ ]*) title=$title'#{}' ;;
        *) exit 0 ;;
    esac
    pane_count=$(tmux -S "$socket" display-message -p -t "$TMUX_PANE" '#{window_panes}' 2>/dev/null) || exit 0
    if [ "$pane_count" = 1 ]; then
        tmux -S "$socket" rename-window -t "$TMUX_PANE" -- "$title" >/dev/null 2>&1 || :
    else
        tmux -S "$socket" select-pane -t "$TMUX_PANE" -T "$title" >/dev/null 2>&1 || :
    fi
elif [ "$1" = clear ]; then
    tmux -S "$socket" set-option -pqu -t "$TMUX_PANE" @rovo_blink_state \; \
        set-option -pqu -t "$TMUX_PANE" @rovo_blink_time \; \
        set-option -pqu -t "$TMUX_PANE" @rovo_blink_order >/dev/null 2>&1 || :
else
    # Allocate order and store the event in one tmux command queue.
    tmux -S "$socket" set-option -gF @rovo_blink_sequence '#{e|+|:#{?@rovo_blink_sequence,#{@rovo_blink_sequence},0},1}' \; \
        set-option -pq -t "$TMUX_PANE" @rovo_blink_time "$(date +%s)" \; \
        set-option -pqF -t "$TMUX_PANE" @rovo_blink_order '#{@rovo_blink_sequence}' \; \
        set-option -pq -t "$TMUX_PANE" @rovo_blink_state "$1" >/dev/null 2>&1 || :
fi
