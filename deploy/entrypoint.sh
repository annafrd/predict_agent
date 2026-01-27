#!/bin/bash
# Entrypoint script to handle permissions and start the application

set -e

# Fix permissions for mounted volumes (runs as root initially)
if [ "$(id -u)" = "0" ]; then
    # Fix ownership of logs directory
    chown -R appuser:appuser /app/logs 2>/dev/null || true

    # Fix ownership of huggingface cache
    chown -R appuser:appuser /home/appuser/.cache 2>/dev/null || true

    # Switch to appuser and run the command
    exec gosu appuser "$@"
else
    # Already running as non-root
    exec "$@"
fi
