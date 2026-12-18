#!/usr/bin/env bash
# Daily snapshot for cron. Logs to logs/snapshot.log (gitignored).
# Set PYTHON if you use a virtual env, e.g. PYTHON=/path/to/.venv/bin/python
set -u
cd "$(dirname "$0")/.." || exit 1
mkdir -p logs
{
  echo "=== $(date '+%Y-%m-%d %H:%M:%S')"
  "${PYTHON:-python3}" -m src.snapshot
  echo "exit code: $?"
} >> logs/snapshot.log 2>&1
