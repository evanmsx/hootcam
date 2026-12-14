#!/usr/bin/env bash
# Create a virtual environment and install HootCam dependencies.
set -euo pipefail

cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
    echo "Error: python3 was not found. Install Python 3.9 to 3.12." >&2
    exit 1
fi

if ! "$PYTHON" -c 'import sys; raise SystemExit(0 if (3, 9) <= sys.version_info[:2] <= (3, 12) else 1)'; then
    echo "Error: HootCam needs Python 3.9 to 3.12." >&2
    echo "Current version: $("$PYTHON" --version)" >&2
    echo "mediapipe 0.10.21 has no packages for newer Python versions." >&2
    exit 1
fi

if [ ! -f requirements.txt ]; then
    echo "Error: requirements.txt is missing." >&2
    exit 1
fi

"$PYTHON" -m venv venv
# shellcheck disable=SC1091
source venv/bin/activate

python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo
echo "Installation complete. Start the app with ./run.sh"
