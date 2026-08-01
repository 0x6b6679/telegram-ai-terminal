# 🤖 Telegram AI Terminal

[![Python](https://img.shields.io/badge/Python-3.7+-blue.svg)](https://python.org)
[![Telegram Bot](https://img.shields.io/badge/Telegram-Bot-blue.svg)](https://core.telegram.org/bots)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![ChatlyAI](https://img.shields.io/badge/AI-ChatlyAI-purple.svg)](https://chatlyapp.ai)

> 🚀 Control your device remotely via Telegram with AI-powered natural language command detection

<div align="center">
  <img src="assets/image1.jpg" alt="Telegram AI Terminal Bot Demo" width="600">
</div>

## ✨ Features

- 🧠 **AI Command Detection** - Natural language → Shell commands via ChatlyAI
- ⚡ **Dual Execution Modes**:
  - **Auto Mode**: Instant execution without confirmation
  - **Manual Mode**: Requires approval before running commands
- 📱 **Cross-Platform**: Works on Termux (Android) & VPS (Linux)
- 🔄 **Auto Token Rotation**: Unlimited free AI usage via ChatlyAI token pool
- 📊 **Smart Output Handling**: Large outputs sent as files automatically
- 🔒 **Security**: Admin-only access with Telegram ID verification
- 💾 **Conversation Memory**: Context-aware AI responses
- 📡 **OpenAI-Compatible API**: FastAPI wrapper for ChatlyAI

## 🎯 How It Works

```
User (Telegram) → Natural Language Request
                         ↓
                   ChatlyAI API
                         ↓
              Command Detection (<CMD>)
                         ↓
           [Mode Check: Auto/Manual]
                         ↓
         Execute Shell Command on Device
                         ↓
           Send Result Back to User
```

## 📦 Installation

### Prerequisites

- Python 3.7+
- Telegram Bot Token (from [@BotFather](https://t.me/BotFather))
- Your Telegram User ID (get from [@userinfobot](https://t.me/userinfobot))

### Setup

```bash
# Clone repository
git clone https://github.com/0x6b6679/telegram-ai-terminal.git
cd telegram-ai-terminal

# Install dependencies
pip install -r requirements.txt

# Set environment variables
export BOT_TOKEN="your_bot_token_here"
export ADMIN_ID="your_telegram_id_here"

# Run bot directly
python3 BotAi.py

# Or use startup script
chmod +x start_bot.sh
./start_bot.sh
```

### Optional: Run FastAPI Wrapper

For OpenAI-compatible API endpoint:

```bash
# Run API server
python3 main.py

# Or use startup script
chmod +x start_api.sh
./start_api.sh

# API available at http://localhost:8000
# Endpoint: POST /v1/chat/completions
# Auth: Bearer sk-chatly-free-unlimited-key-12345
```

## 🎮 Usage

<div align="center">
  <img src="assets/image1.jpg" alt="Bot Usage Example" width="500">
</div>

### Basic Commands

- `/start` - Show welcome message and current mode
- `/mode` - Toggle between Auto/Manual execution mode

### Examples

**General Questions:**
```
You: What time is it?
Bot: 💬 It's currently [time]
```

**System Commands (Auto Mode):**
```
You: Check disk space
Bot: ⚡ AUTO MODE - Executing command...
     📋 Execution Result
     Filesystem      Size  Used Avail Use% Mounted on
     /dev/sda1       50G   20G   28G  42% /
```

**File Operations (Manual Mode):**
```
You: Create a file test.txt with "Hello World"
Bot: 🔒 MANUAL MODE
     🤔 Do you want to execute this command?
     `echo "Hello World" > test.txt`
     [✅ Execute] [❌ Cancel]
```

### Execution Modes

**⚡ Auto Mode** - For trusted operations:
- Time/date queries
- System info (battery, RAM, disk)
- Listing files/directories
- Non-destructive reads

**🔒 Manual Mode** - For sensitive operations:
- File creation/deletion
- System configuration changes
- Network operations
- Anything that modifies state

## 🔧 Configuration

### Environment Variables

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `BOT_TOKEN` | Telegram Bot Token | Yes | - |
| `ADMIN_ID` | Your Telegram User ID | Yes | - |

### Files Generated

- `chatly_tokens.json` - Token pool for ChatlyAI rotation
- `user_modes.json` - Stores user execution mode preferences

## 🏗️ Architecture

### Token Rotation System

- Pool of 5 ChatlyAI tokens
- LRU (Least Recently Used) selection
- Auto-rotation on 401/403/429 errors
- Automatic signup for new tokens

```python
# Token pool example
[
  {
    "token": "eyJ...",
    "email": "random@temp.com",
    "created_at": "2026-01-01T12:00:00",
    "last_used": "2026-01-01T13:30:00"
  }
]
```

### Command Detection Flow

1. User sends message to Telegram bot
2. Bot forwards to ChatlyAI API with context
3. ChatlyAI returns response with `<CMD>command</CMD>` tags
4. Bot extracts command and checks user mode
5. Execute (auto) or ask permission (manual)
6. Send result back to user

## 🌐 API Wrapper Usage

The FastAPI wrapper makes ChatlyAI compatible with OpenAI clients:

```bash
# Using curl
curl http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-chatly-free-unlimited-key-12345" \
  -H "Content-Type: application/json" \
  -d '{
    "model": "gpt-4o-mini",
    "messages": [{"role": "user", "content": "Hello!"}]
  }'

# Using Python OpenAI client
from openai import OpenAI
client = OpenAI(
    base_url="http://localhost:8000/v1",
    api_key="sk-chatly-free-unlimited-key-12345"
)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Hello!"}]
)
```

### Available Models

- `gpt-3.5-turbo`
- `gpt-4`
- `gpt-4o`
- `gpt-4o-mini`
- `gpt-5-nano`
- `code-davinci-002`
- `code-cushman-001`

## 🔒 Security Features

- ✅ Admin-only access (Telegram ID verification)
- ✅ Manual mode for dangerous commands
- ✅ No command injection (subprocess with shell=True isolated)
- ✅ Conversation memory limited to last 10 messages
- ✅ Token rotation prevents quota exhaustion

### ⚠️ Security Warnings

- Bot runs with your user privileges
- Be careful in Auto Mode with untrusted queries
- Review commands in Manual Mode before approval
- Don't share your BOT_TOKEN or expose API publicly

## 🐛 Troubleshooting

### Bot not responding?

```bash
# Check if bot is running
ps aux | grep BotAi.py

# Check logs
python3 BotAi.py  # Run in foreground to see errors
```

### Token rotation failing?

```bash
# Delete token file to reset
rm chatly_tokens.json

# Bot will auto-signup new tokens on next run
```

### Commands not executing?

1. Check your Telegram ID matches `ADMIN_ID`
2. Verify bot has permissions (Termux storage, etc.)
3. Try switching between Auto/Manual modes

### API wrapper issues?

```bash
# Check if port 8000 is available
lsof -i :8000

# Kill existing process
kill $(lsof -t -i:8000)

# Restart API
python3 main.py
```

## 📚 Use Cases

### Termux (Android)
- Check battery status
- Open apps remotely
- File management
- Download files
- Run Python scripts

### VPS (Linux)
- Server monitoring
- Restart services
- Check logs
- Deploy applications
- Database management

## 🤝 Contributing

Contributions welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Ideas for Contribution

- [ ] Multi-language support
- [ ] Docker containerization
- [ ] Command whitelist/blacklist
- [ ] Scheduled commands (cron-like)
- [ ] Multi-user support
- [ ] Web dashboard for monitoring
- [ ] Unit tests

## 📜 License

MIT License - see [LICENSE](LICENSE) file for details

## 🙏 Credits

- **Original Idea**: [@imkaclub](https://t.me/imkaclub)
- **Community**: [@xsocietyforums](https://t.me/xsocietyforums)
- **AI Provider**: [ChatlyAI](https://chatlyapp.ai)

## ⚡ Support

- GitHub Issues: [Report bugs/features](https://github.com/0x6b6679/telegram-ai-terminal/issues)
- Telegram: [@imkaclub](https://t.me/imkaclub)
- Forum: [@xsocietyforums](https://t.me/xsocietyforums)

---

**⚠️ Disclaimer**: This tool is for educational and personal use. Use responsibly and at your own risk. The authors are not responsible for any misuse or damage caused by this software.

**🌟 Star this repo** if you find it useful!
