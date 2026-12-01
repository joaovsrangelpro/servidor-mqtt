#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/.."
exec "${ROVER_PYTHON:-python3}" -c 'from rover.video import verify_h264; import json, sys; print(json.dumps(verify_h264(sys.argv[1], int(sys.argv[2]))))' "$@"
