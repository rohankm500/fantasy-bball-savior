#!/bin/bash
# Daily job: take today's snapshot, then check for missing days.
# launchd runs this with a bare environment, so the install script passes in
# the repo path and the Python to use. Output goes to data/raw/logs/.

REPO_DIR="${REPO_DIR:-$(cd "$(dirname "$0")/.." && pwd)}"
PYTHON="${PYTHON:-python3}"
LOG_DIR="$REPO_DIR/data/raw/logs"
LOG="$LOG_DIR/snapshot.log"

mkdir -p "$LOG_DIR"
cd "$REPO_DIR" || exit 1

notify() {
    # Mac pop-up. Quietly does nothing on other systems.
    command -v osascript >/dev/null 2>&1 &&
        osascript -e "display notification \"$1\" with title \"Fantasy snapshot\""
}

{
    echo "=== $(date '+%Y-%m-%d %H:%M:%S %Z') ==="
    "$PYTHON" -m src.snapshot
    snap_status=$?
    "$PYTHON" -m src.snapshot --check
    check_status=$?
} >>"$LOG" 2>&1

if [ "$snap_status" -ne 0 ]; then
    notify "Snapshot FAILED. See data/raw/logs/snapshot.log"
    exit "$snap_status"
elif [ "$check_status" -ne 0 ]; then
    notify "Snapshot saved, but some days are missing. Run --check."
fi
exit 0
