#!/bin/sh
# Stable public entry point for existing Rovo hook configurations.
set -eu
plugin_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec sh "$plugin_dir/scripts/notify.sh" "$@"
