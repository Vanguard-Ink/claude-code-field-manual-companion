#!/usr/bin/env sh
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$here/.."
exec "${CCFM_PYTHON:-python}" -m pytest tools/tests/test_ci.py -q -k 'fence or independent_grade or unknown_base'
