#!/bin/bash
set -e

# Sync Python dependencies if pyproject.toml exists
if [ -f "pyproject.toml" ]; then
    echo "Syncing Python dependencies..."
    uv sync --all-extras --dev --quiet
fi

# Execute the command passed to the container
exec "$@"
