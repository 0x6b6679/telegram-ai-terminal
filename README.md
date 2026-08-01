# Telegram AI Terminal

[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://python.org)
[![Telegram Bot](https://img.shields.io/badge/Telegram-Bot-blue.svg)](https://core.telegram.org/bots)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![ChatlyAI](https://img.shields.io/badge/AI-ChatlyAI-purple.svg)](https://chatlyapp.ai)

Control your device remotely via Telegram with AI-powered natural language command detection.

<div align="center">
  <img src="assets/image1.jpg" alt="Telegram AI Terminal Bot Demo" width="600">
</div>

## Overview

This project uses **reverse-engineered ChatlyAI API** to provide unlimited free AI conversations for remote device control. By analyzing ChatlyAI's mobile app traffic, we replicated their authentication flow and implemented automatic token rotation to bypass rate limits.

The bot translates natural language requests into shell commands and executes them on your device (Android via Termux or Linux VPS), then returns the output back to Telegram.

## Features

**Core Functionality**
- AI-powered command detection using reverse-engineered ChatlyAI API
- Natural language to shell command translation
- Cross-platform support (Termux Android & Linux VPS)
- Automatic environment detection and command adaptation

**Execution Modes**
- **Auto Mode**: Instant execution without confirmation
- **Manual Mode**: Requires approval before running commands

**Token Management**
- Automatic token rotation with LRU (Least Recently Used) strategy
- Pool of 5 tokens for load balancing
- Auto-signup for new tokens when needed
- Handles 401/403/429 errors gracefully

**Output Handling**
- Smart message splitting for large outputs
- Automatic file upload for outputs >4000 characters
- Markdown formatting support

**Security**
- Admin-only access via Telegram ID verification
- Conversation memory limited to last 10 messages
- Isolated subprocess execution

## Technical Details

### Reverse Engineering Approach

ChatlyAI's mobile app uses a simple JWT-based authentication:

1. **Signup Endpoint**: `POST https://chatlyapp.ai/api/v1/signup/`
   - No email/password required
   - Returns JWT token instantly
   - No rate limiting on signup

2. **Chat Endpoint**: `POST https://chatlyapp.ai/api/v1/chats`
   - Streaming SSE responses
   - Bearer token authentication
   - Models: gpt-3.5-turbo, gpt-4, gpt-4o, gpt-4o-mini, gpt-5-nano

3. **Token Rotation**: When a token hits rate limit (429) or expires (401/403), we:
   - Remove failed token from pool
   - Signup for new token automatically
   - Retry request with fresh token

This approach provides unlimited free access by maintaining a rotating pool of tokens.

### Architecture

```
User (Telegram)
    ↓
Natural Language Request
    ↓
ChatlyAI API (reverse engineered)
    ↓
Command Detection (<CMD>tag</CMD>)
    ↓
Mode Check (Auto/Manual)
    ↓
Shell Execution (subprocess)
    ↓
Result → Telegram
```

### Token Pool Management

```python
# LRU selection
tokens.sort(key=lambda x: x['last_used'])
token = tokens[0]  # Use oldest token

# Auto-rotation on error
if status_code in [401, 403, 429]:
    remove_failed_token()
    signup_new_token()
    retry_request()
```

## Installation

### Prerequisites

- Python 3.7+
- Telegram Bot Token (get from [@BotFather](https://t.me/BotFather))
- Your Telegram User ID (get from [@userinfobot](https://t.me/userinfobot))

### Setup

```bash
# Clone repository
git clone https://github.com/0x6b6679/telegram-ai-terminal.git
cd telegram-ai-terminal

# Install dependencies
pip install -r requirements.txt

# Configure credentials
export BOT_TOKEN="your_bot_token_here"
export ADMIN_ID="your_telegram_id_here"

# Run bot
python3 BotAi.py

# Or use startup script
chmod +x start_bot.sh
./start_bot.sh
```

### Optional: FastAPI Wrapper

Provides OpenAI-compatible API endpoint for use with other tools (Crush AI, LibreChat, etc):

```bash
# Run API server
python3 main.py

# Or use startup script
chmod +x start_api.sh
./start_api.sh

# Server available at http://localhost:8000
```

## Usage

### Bot Commands

- `/start` - Show welcome message and current mode
- `/mode` - Toggle between Auto/Manual execution mode

### Examples

**General Queries**
```
You: What time is it?
Bot: It's currently [time]
```

**System Commands (Auto Mode)**
```
You: Check disk space
Bot: [Executing command...]
     Filesystem      Size  Used Avail Use% Mounted on
     /dev/sda1       50G   20G   28G  42% /
```

**File Operations (Manual Mode)**
```
You: Create file test.txt with "Hello World"
Bot: Do you want to execute this command?
     `echo "Hello World" > test.txt`
     [Execute] [Cancel]
```

### Execution Modes

**Auto Mode** - For trusted operations:
- Time/date queries
- System info (battery, RAM, disk)
- Listing files/directories
- Non-destructive reads

**Manual Mode** - For sensitive operations:
- File creation/deletion
- System configuration changes
- Network operations
- Anything that modifies state

## API Wrapper Usage

The FastAPI wrapper makes ChatlyAI compatible with OpenAI-style clients:

```bash
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-chatly-free-unlimited-key-12345" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'
```

**Python Example**
```python
from openai import OpenAI

client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="sk-chatly-free-unlimited-key-12345"
)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Hello!"}]
)

print(response.choices[0].message.content)
```

### Available Models

- gpt-3.5-turbo
- gpt-4
- gpt-4o
- gpt-4o-mini
- gpt-5-nano
- code-davinci-002 (mapped to gpt-4o)
- code-cushman-001 (mapped to gpt-3.5-turbo)

## Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `BOT_TOKEN` | Telegram Bot Token | Yes | - |
| `ADMIN_ID` | Your Telegram User ID | Yes | - |

### Files Generated

- `chatly_tokens.json` - Token pool for rotation
- `user_modes.json` - User execution mode preferences
- `bot.log` - Bot runtime logs

## Security

**Built-in Protection**
- Admin-only access via Telegram ID verification
- Manual mode for dangerous commands
- Conversation memory limited to 10 messages
- Subprocess isolation

**Warnings**
- Bot runs with your user privileges
- Be cautious with Auto Mode
- Review commands in Manual Mode before approval
- Don't share BOT_TOKEN or expose API publicly
- This uses reverse-engineered API - may break if ChatlyAI changes their backend

## Troubleshooting

### Bot not responding

```bash
# Check process
ps aux | grep BotAi.py

# View logs
tail -f bot.log

# Restart bot
pkill -f BotAi.py
python3 BotAi.py
```

### Token rotation failing

```bash
# Clear token cache
rm chatly_tokens.json

# Bot will auto-generate new tokens on next run
```

### Commands not executing

1. Verify your Telegram ID matches `ADMIN_ID`
2. Check bot has necessary permissions (storage access on Termux)
3. Try switching between Auto/Manual modes
4. Check logs for error messages

### API wrapper issues

```bash
# Check port availability
lsof -i :8000

# Kill existing process
kill $(lsof -t -i:8000)

# Restart API
python3 main.py
```

## Use Cases

### Termux (Android)
- Remote file management
- Battery status monitoring
- App launching
- Script execution
- Download management

### VPS (Linux)
- Server monitoring
- Service management
- Log viewing
- Application deployment
- Database operations

## Legal & Ethical Notice

This project uses reverse-engineered API from ChatlyAI. While the signup endpoint is publicly accessible and requires no authentication, this approach:

- May violate ChatlyAI's Terms of Service
- Could stop working if ChatlyAI implements rate limiting on signups
- Is intended for educational and personal use only
- Should not be used for commercial purposes without permission

**Use at your own risk.** The authors are not responsible for any consequences of using this software.

## Contributing

Contributions welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

**Ideas for improvement:**
- Command whitelist/blacklist system
- Scheduled commands (cron-like)
- Multi-user support
- Web dashboard
- Docker containerization
- Unit tests

## License

MIT License - see [LICENSE](LICENSE) file.

## Credits

- **Author**: [@imkaclub](https://t.me/imkaclub)
- **Community**: [@xsocietyforums](https://t.me/xsocietyforums)
- **AI Provider**: [ChatlyAI](https://chatlyapp.ai) (reverse engineered)

## Support

- GitHub Issues: [Report bugs/features](https://github.com/0x6b6679/telegram-ai-terminal/issues)
- Telegram: [@imkaclub](https://t.me/imkaclub)
- Forum: [@xsocietyforums](https://t.me/xsocietyforums)

---

**Disclaimer**: This tool is for educational and personal use. Use responsibly and at your own risk. The authors are not responsible for any misuse or damage caused by this software.
