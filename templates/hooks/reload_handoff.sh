#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${CCFM_PYTHON:-python}" "$HERE/reload_handoff.py" "$@"
