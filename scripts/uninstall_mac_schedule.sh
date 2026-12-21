#!/bin/bash
# Remove the daily snapshot job. Saved snapshots are left untouched.
LABEL="local.fantasy-bball-savior.snapshot"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
rm -f "$PLIST"
echo "Removed $LABEL."
