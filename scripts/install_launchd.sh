#!/usr/bin/env bash
# Schedule the daily snapshot on macOS with launchd.
#
#   scripts/install_launchd.sh              install, runs daily at 9:07 am
#   scripts/install_launchd.sh --hour 7     install, runs daily at 7:07 am
#   scripts/install_launchd.sh --dry-run    print the job file, change nothing
#   scripts/install_launchd.sh --uninstall  remove the schedule
#
# If the Mac is asleep at run time, launchd runs the job when it wakes.
# If the Mac is shut down, that day's run is skipped.
set -euo pipefail

LABEL="com.fantasy-bball-savior.snapshot"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
HOUR=9
MINUTE=7
DRY_RUN=0

while [ $# -gt 0 ]; do
  case "$1" in
    --hour) HOUR="$2"; shift 2 ;;
    --dry-run) DRY_RUN=1; shift ;;
    --uninstall)
      launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
      rm -f "$PLIST"
      echo "Removed the daily snapshot schedule."
      exit 0 ;;
    *) echo "Unknown option: $1"; exit 1 ;;
  esac
done

PYTHON="$(command -v python3 || true)"
if [ -z "$PYTHON" ]; then
  echo "python3 not found. Install Python 3 first."; exit 1
fi
if ! "$PYTHON" -c "import espn_api, pandas, dotenv" 2>/dev/null; then
  echo "$PYTHON is missing the project's libraries. Run: pip3 install -r requirements.txt"; exit 1
fi
if [ ! -f "$REPO/.env" ]; then
  echo "No .env found in $REPO. Create it first (see README)."; exit 1
fi

case "$REPO" in
  "$HOME/Documents"*|"$HOME/Desktop"*|"$HOME/Downloads"*)
    echo "Note: the repo is in Documents, Desktop or Downloads. macOS may block"
    echo "background jobs there. If logs/launchd.log says 'Operation not permitted',"
    echo "move the repo (e.g. to ~/code) and run this script again."
    echo ;;
esac

PLIST_BODY="<?xml version=\"1.0\" encoding=\"UTF-8\"?>
<!DOCTYPE plist PUBLIC \"-//Apple//DTD PLIST 1.0//EN\" \"http://www.apple.com/DTDs/PropertyList-1.0.dtd\">
<plist version=\"1.0\">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>$REPO/scripts/daily_snapshot.sh</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>
    <key>PYTHON</key><string>$PYTHON</string>
  </dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Hour</key><integer>$HOUR</integer>
    <key>Minute</key><integer>$MINUTE</integer>
  </dict>
  <key>StandardOutPath</key><string>$REPO/logs/launchd.log</string>
  <key>StandardErrorPath</key><string>$REPO/logs/launchd.log</string>
</dict>
</plist>"

if [ "$DRY_RUN" -eq 1 ]; then
  echo "$PLIST_BODY"; exit 0
fi

mkdir -p "$HOME/Library/LaunchAgents" "$REPO/logs"
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
echo "$PLIST_BODY" > "$PLIST"
launchctl bootstrap "gui/$(id -u)" "$PLIST"

printf 'Scheduled: daily at %d:%02d. Output goes to logs/snapshot.log.\n' "$HOUR" "$MINUTE"
echo "Test it now:  launchctl kickstart gui/$(id -u)/$LABEL"
