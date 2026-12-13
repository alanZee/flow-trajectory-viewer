#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
export MPLCONFIGDIR="$PWD/.matplotlib"
PYTHON="${FLOW_VIEWER_PYTHON:-$PWD/.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
    printf '%s\n' 'Missing viewer environment. See README.md for installation.' >&2
    exit 1
fi
exec "$PYTHON" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --server.headless true --browser.gatherUsageStats false
