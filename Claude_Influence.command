#!/bin/bash
# Double-click this file to launch Claude Influence Studio
# It opens a web UI in your browser for generating reels

cd "$(dirname "$0")"

# Check if venv exists
if [ ! -d "venv" ]; then
    echo ""
    echo "  First-time setup required!"
    echo "  Running setup.sh..."
    echo ""
    bash setup.sh
fi

# Activate venv
source venv/bin/activate

# Check Flask is installed
if ! python -c "import flask" 2>/dev/null; then
    echo "  Installing Flask..."
    pip install flask >/dev/null 2>&1
fi

# Kill any previous instance running on port 5555
OLD_PID=$(lsof -ti :5555 2>/dev/null)
if [ -n "$OLD_PID" ]; then
    echo "  Closing previous session (PID $OLD_PID)..."
    kill $OLD_PID 2>/dev/null
    sleep 1
    # Force kill if still running
    if lsof -ti :5555 >/dev/null 2>&1; then
        kill -9 $(lsof -ti :5555) 2>/dev/null
    fi
fi

echo ""
echo "  ========================================="
echo "    Claude Influence Studio"
echo "    Opening in your browser..."
echo "    Press Ctrl+C to stop the server"
echo "  ========================================="
echo ""

python scripts/server.py
