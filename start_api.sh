#!/bin/bash
# Startup script for FastAPI Wrapper

GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${GREEN}🚀 Starting ChatlyAI API Wrapper...${NC}"

# Check dependencies
if ! python3 -c "import fastapi" 2>/dev/null; then
    echo -e "${RED}❌ FastAPI not installed${NC}"
    echo "Install with: pip install -r requirements.txt"
    exit 1
fi

# Check port 8000
if lsof -Pi :8000 -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${RED}⚠️  Port 8000 already in use!${NC}"
    echo "Kill with: kill \$(lsof -t -i:8000)"
    exit 1
fi

# Run API
echo -e "${GREEN}✅ API running on http://localhost:8000${NC}"
echo -e "${GREEN}📡 Endpoint: /v1/chat/completions${NC}"
python3 main.py
