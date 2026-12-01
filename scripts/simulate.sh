#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
exec "${ROVER_PYTHON:-python3}" -m rover sim "$@"
