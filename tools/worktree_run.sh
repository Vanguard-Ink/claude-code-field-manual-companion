#!/bin/sh
# Forward arguments and stdin to the native Python tool.
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${CCFM_PYTHON:-python3}" "$HERE/worktree_run.py" "$@"