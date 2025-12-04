#!/bin/bash
set -e

# Ensure config directory exists and is writable
CONFIG_DIR="${CALIBRE_CONFIG_DIR:-/config}"

# Create config directory if it doesn't exist
if [ ! -d "$CONFIG_DIR" ]; then
    echo "Creating config directory: $CONFIG_DIR"
    mkdir -p "$CONFIG_DIR"
fi

# Check if we can write to config directory
if [ ! -w "$CONFIG_DIR" ]; then
    echo "Warning: Config directory $CONFIG_DIR is not writable"
    echo "Attempting to use /tmp as fallback..."
    export CALIBRE_CONFIG_DIR="/tmp"
    CONFIG_DIR="/tmp"
fi

echo "Using config directory: $CONFIG_DIR"

# Start the application
exec python cps.py "$@"
