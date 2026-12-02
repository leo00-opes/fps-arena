#!/bin/bash
#
# FPS Arena - macOS launcher
# ---------------------------------------------------------------------------
# Double-click this file in Finder, or run `./start.command` in Terminal.
#
# The script automatically:
#   1. finds a Python 3.10+ interpreter,
#   2. creates a local virtual environment (.venv) on first launch,
#   3. installs the packages listed in requirements.txt,
#   4. starts the game with `python main.py`.
#
# It must be executable. If macOS refuses to run it, execute once in Terminal:
#     chmod +x start.command
#
# If Gatekeeper blocks the file because it was downloaded, either right-click
# it and choose "Open", or clear the quarantine flag once with:
#     xattr -d com.apple.quarantine start.command
# ---------------------------------------------------------------------------

set -u

cd "$(dirname "$0")" || {
    echo "ERROR: cannot enter the game folder."
    exit 1
}

pause_and_exit() {
    echo
    read -r -p "Press Enter to close this window..." _
    exit "${1:-1}"
}

echo "=========================================="
echo "  FPS Arena - launcher"
echo "=========================================="
echo "Game folder: $(pwd)"
echo

# ---------------------------------------------------------------------------
# 1) Locate a Python 3.10+ interpreter
# ---------------------------------------------------------------------------
PYTHON_BIN=""

for candidate in python3.13 python3.12 python3.11 python3.10 python3 \
                 /opt/homebrew/bin/python3 /usr/local/bin/python3 /opt/local/bin/python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        version=$("$candidate" -c 'import sys; print("%d.%d" % (sys.version_info[0], sys.version_info[1]))' 2>/dev/null)
        [ -n "$version" ] || continue
        major="${version%%.*}"
        minor="${version##*.}"
        if [ "$major" -eq 3 ] 2>/dev/null && [ "$minor" -ge 10 ] 2>/dev/null; then
            PYTHON_BIN="$candidate"
            break
        fi
    fi
done

if [ -z "$PYTHON_BIN" ]; then
    echo "ERROR: Python 3.10 or newer was not found."
    echo
    echo "Install it from https://www.python.org/downloads/"
    echo "or run:  brew install python"
    echo "then start this script again."
    pause_and_exit 1
fi

echo "Python found: $PYTHON_BIN ($("$PYTHON_BIN" --version 2>&1))"
echo

# ---------------------------------------------------------------------------
# 2) Create/refresh the virtual environment and install dependencies
# ---------------------------------------------------------------------------
VENV_DIR=".venv"

venv_is_usable() {
    [ -x "$VENV_DIR/bin/python" ] || return 1
    "$VENV_DIR/bin/python" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1
}

if ! venv_is_usable; then
    echo "Creating virtual environment in .venv ..."
    rm -rf "$VENV_DIR"
    if ! "$PYTHON_BIN" -m venv "$VENV_DIR"; then
        echo "ERROR: could not create the virtual environment."
        pause_and_exit 1
    fi
fi

echo "Installing dependencies from requirements.txt ..."
# Keep pip quiet on success but show the real install output and exit status.
"$VENV_DIR/bin/python" -m pip install --upgrade pip --quiet
if ! "$VENV_DIR/bin/python" -m pip install -r requirements.txt; then
    echo
    echo "ERROR: dependency installation failed."
    echo "Check your internet connection, then retry with:"
    echo "    $VENV_DIR/bin/python -m pip install -r requirements.txt"
    pause_and_exit 1
fi

# ---------------------------------------------------------------------------
# 3) Launch the game
# ---------------------------------------------------------------------------
echo
echo "Starting FPS Arena ..."
echo
exec "$VENV_DIR/bin/python" main.py
