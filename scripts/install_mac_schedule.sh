#!/bin/bash
# Install a launchd job that runs the daily snapshot on this Mac.
#
#   scripts/install_mac_schedule.sh            # 8:00 AM local time
#   scripts/install_mac_schedule.sh 9 30       # 9:30 AM local time
#   scripts/install_mac_schedule.sh --dry-run  # print the job, install nothing
#
# If the Mac is asleep at that time, launchd runs the job on wake.
# If it is powered off, that day is skipped (`--check` will show it).

set -euo pipefail

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then DRY_RUN=1; shift; fi
HOUR="${1:-8}"
MINUTE="${2:-0}"

LABEL="local.fantasy-bball-savior.snapshot"
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
PYTHON="$(command -v python3)"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

case "$REPO_DIR" in
    "$HOME/Documents"*|"$HOME/Desktop"*|"$HOME/Downloads"*)
        echo "Warning: the repo is in Documents, Desktop, or Downloads."
        echo "macOS blocks background jobs from those folders unless /bin/bash"
        echo "has Full Disk Access. Easiest fix: move the repo, e.g. to ~/code."
        ;;
esac

# Make sure this Python can run the project before scheduling it.
(cd "$REPO_DIR" && "$PYTHON" -c "import espn_api, dotenv") || {
    echo "$PYTHON can't import the project's packages."
    echo "Run: $PYTHON -m pip install -r requirements.txt"
    exit 1
}

PLIST_BODY="<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
    <key>Label</key><string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>/bin/bash</string>
        <string>$REPO_DIR/scripts/run_snapshot.sh</string>
    </array>
    <key>EnvironmentVariables</key>
    <dict>
        <key>REPO_DIR</key><string>$REPO_DIR</string>
        <key>PYTHON</key><string>$PYTHON</string>
    </dict>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key><integer>$HOUR</integer>
        <key>Minute</key><integer>$MINUTE</integer>
    </dict>
    <key>StandardOutPath</key><string>$REPO_DIR/data/raw/logs/launchd.log</string>
    <key>StandardErrorPath</key><string>$REPO_DIR/data/raw/logs/launchd.log</string>
</dict>
</plist>"

if [ "$DRY_RUN" -eq 1 ]; then
    echo "$PLIST_BODY"
    exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$REPO_DIR/data/raw/logs"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true  # replace old copy
echo "$PLIST_BODY" >"$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"
printf "Installed. Snapshot runs daily at %d:%02d local time.\n" "$HOUR" "$MINUTE"
echo "Run it now to test: launchctl kickstart gui/$(id -u)/$LABEL"
echo "Log: $REPO_DIR/data/raw/logs/snapshot.log"
