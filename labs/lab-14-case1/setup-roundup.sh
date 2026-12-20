#!/bin/sh
HERE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
exec "${CCFM_PYTHON:-python3}" "$HERE/prepare_roundup.py" --clone "$@"

