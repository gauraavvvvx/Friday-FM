#!/bin/bash
# Friday FM - Start both ngrok and Flask app

set -e

PROJECT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
VENV_PYTHON="$PROJECT_DIR/venv/bin/python"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}🎙️  Friday FM - Starting services...${NC}"

# Start ngrok in the background
echo -e "${GREEN}✓ Starting ngrok tunnel...${NC}"
ngrok http 5000 > /dev/null 2>&1 &
NGROK_PID=$!

# Give ngrok a moment to start
sleep 2

# Check if ngrok started successfully
if ! kill -0 $NGROK_PID 2>/dev/null; then
    echo "❌ Failed to start ngrok. Is it installed?"
    exit 1
fi

echo -e "${GREEN}✓ ngrok tunnel started (PID: $NGROK_PID)${NC}"

# Function to cleanup on exit
cleanup() {
    echo -e "\n${BLUE}Shutting down services...${NC}"
    kill $NGROK_PID 2>/dev/null || true
    echo -e "${GREEN}✓ All services stopped${NC}"
}

# Set trap to cleanup on exit
trap cleanup EXIT INT TERM

# Start Flask app in foreground
echo -e "${GREEN}✓ Starting Flask app...${NC}"
echo -e "${BLUE}========================================${NC}"
cd "$PROJECT_DIR"
$VENV_PYTHON app.py
