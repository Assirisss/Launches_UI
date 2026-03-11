#!/bin/sh
set -e

# Ensure bind-mounted directories are writable by appuser
for dir in /app/telegram_sessions /app/materials /app/media; do
    mkdir -p "$dir"
    chown appuser:appuser "$dir"
done

exec gosu appuser "$@"
