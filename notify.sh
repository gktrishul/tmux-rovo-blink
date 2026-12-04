#!/bin/sh
# Rovo event hook. Only the event argument is used; stdin is not read.
case ${1-} in
    waiting|done|clear) ;;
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
if [ "$1" = clear ]; then
    tmux -S "$socket" set-option -pqu -t "$TMUX_PANE" @rovo_blink_state >/dev/null 2>&1 || :
else
    tmux -S "$socket" set-option -pq -t "$TMUX_PANE" @rovo_blink_state "$1" >/dev/null 2>&1 || :
fi
