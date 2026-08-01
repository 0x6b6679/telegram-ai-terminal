#!/bin/bash
# Startup script for Telegram Bot

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo -e "${GREEN}🤖 Starting Telegram AI Terminal Bot...${NC}"

# Check environment variables
if [ -z "$BOT_TOKEN" ]; then
    echo -e "${RED}❌ BOT_TOKEN not found!${NC}"
    echo "Set it with: export BOT_TOKEN='your_token'"
    exit 1
fi

if [ -z "$ADMIN_ID" ]; then
    echo -e "${RED}❌ ADMIN_ID not found!${NC}"
    echo "Set it with: export ADMIN_ID='your_telegram_id'"
    exit 1
fi

# Check dependencies
if ! python3 -c "import telebot" 2>/dev/null; then
    echo -e "${RED}❌ pytelegrambotapi not installed${NC}"
    echo "Install with: pip install -r requirements.txt"
    exit 1
fi

# Run bot
echo -e "${GREEN}✅ Starting bot...${NC}"
python3 BotAi.py
