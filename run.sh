#!/usr/bin/env bash
# Start the HootCam server.
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f venv/bin/activate ]; then
    echo "Error: venv is missing. Run ./install.sh first." >&2
    exit 1
fi

# shellcheck disable=SC1091
source venv/bin/activate

exec python app.py
