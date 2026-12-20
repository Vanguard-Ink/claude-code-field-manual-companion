#!/usr/bin/env sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${CCFM_PYTHON:-python}" "$here/parse_results.py" "$@"
