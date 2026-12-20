#!/bin/sh
set -eu
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${CCFM_PYTHON:-python}" "$HERE/pre_skill_shell_guard.py" "$@"
