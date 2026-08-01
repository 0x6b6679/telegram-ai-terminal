import telebot
import requests
import subprocess
import json
import re
import os
import random
import string
from datetime import datetime

bot_token = os.getenv("BOT_TOKEN", "BOT_TOKEN_HERE")
admin_id = int(os.getenv("ADMIN_ID", "YOUR_TELEGRAM_ID_HERE")) 

bot = telebot.TeleBot(bot_token)
conversations_memory = {}
pending_commands = {}
user_modes = {}  # Store mode per user

TOKEN_FILE = "chatly_tokens.json"
MODE_FILE = "user_modes.json"
MAX_TOKENS = 5

# Detect environment
def detect_environment():
    """Detect if running on Termux or VPS"""
    if os.path.exists('/data/data/com.termux'):
        return "TERMUX"
    return "VPS"

ENVIRONMENT = detect_environment()

def load_user_modes():
    """Load user modes from file"""
    if os.path.exists(MODE_FILE):
        try:
            with open(MODE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_user_modes(modes):
    """Save user modes to file"""
    with open(MODE_FILE, 'w') as f:
        json.dump(modes, f, indent=2)

def get_user_mode(user_id):
    """Get user mode (default: manual)"""
    global user_modes
    if not user_modes:
        user_modes = load_user_modes()
    return user_modes.get(str(user_id), "manual")

def set_user_mode(user_id, mode):
    """Set user mode (auto/manual)"""
    global user_modes
    if not user_modes:
        user_modes = load_user_modes()
    user_modes[str(user_id)] = mode
    save_user_modes(user_modes)

class ChatlyAI:
    def __init__(self):
        self.signup_url = "https://chatlyapp.ai/api/v1/signup/"
        self.chat_url = "https://chatlyapp.ai/api/v1/chats"
        self.current_token = None

    def load_tokens(self):
        """Load token list from file"""
        if os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_tokens(self, tokens):
        """Save token list to file"""
        with open(TOKEN_FILE, 'w') as f:
            json.dump(tokens, f, indent=2)

    def generate_random_email(self):
        """Generate random email for signup"""
        random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        return f"{random_str}@temp.com"

    def signup_new_account(self):
        """Signup new account and return token"""
        headers = {
            "User-Agent": "okhttp/4.12.0",
            "Accept-Encoding": "gzip",
            "Content-Length": "0"
        }
        try:
            res = requests.post(self.signup_url, headers=headers).json()
            new_token = res.get("accessToken", None)
            if new_token:
                return {
                    "token": new_token,
                    "email": self.generate_random_email(),
                    "created_at": datetime.now().isoformat(),
                    "last_used": datetime.now().isoformat()
                }
        except:
            pass
        return None

    def get_valid_token(self):
        """Get valid token, or create new if needed"""
        tokens = self.load_tokens()
        
        # If there are old tokens, use the least recently used one
        if tokens:
            # Sort by last_used (oldest first)
            tokens.sort(key=lambda x: x.get('last_used', ''))
            token_data = tokens[0]
            self.current_token = token_data['token']
            return token_data
        
        # No tokens available, create new one
        new_token_data = self.signup_new_account()
        if new_token_data:
            self.current_token = new_token_data['token']
            tokens = [new_token_data]
            self.save_tokens(tokens)
            return new_token_data
        
        return None

    def rotate_token(self, failed_token):
        """Rotate token: remove failed one, signup new if needed"""
        tokens = self.load_tokens()
        
        # Remove failed token
        tokens = [t for t in tokens if t['token'] != failed_token]
        
        # Find another available token
        if tokens:
            tokens[0]['last_used'] = datetime.now().isoformat()
            self.save_tokens(tokens)
            self.current_token = tokens[0]['token']
            return tokens[0]
        
        # No other tokens, signup new
        new_token_data = self.signup_new_account()
        if new_token_data:
            self.current_token = new_token_data['token']
            tokens = [new_token_data]
            self.save_tokens(tokens)
            return new_token_data
        
        return None

    def update_token_usage(self, token):
        """Update last usage time of token"""
        tokens = self.load_tokens()
        for t in tokens:
            if t['token'] == token:
                t['last_used'] = datetime.now().isoformat()
                break
        
        # Keep maximum tokens in pool
        if len(tokens) > MAX_TOKENS:
            tokens = tokens[-MAX_TOKENS:]
        
        self.save_tokens(tokens)

    def generate_response(self, user_text, context=""):
        # Get valid token
        token_data = self.get_valid_token()
        if not token_data:
            return "❌ Failed to obtain token for ChatlyAI"
        
        headers = {
            "User-Agent": "okhttp/4.12.0",
            "Accept-Encoding": "gzip",
            "Authorization": f"Bearer {self.current_token}",
            "Content-Type": "application/json; charset=UTF-8"
        }
        
        # System prompt adapted to environment
        env_specific = ""
        if ENVIRONMENT == "TERMUX":
            env_specific = (
                "You are running in Termux Android environment. "
                "Use Android commands like am start, termux-battery-status, etc. "
                "Default path: /storage/emulated/0/ or ~/storage/shared/"
            )
        else:
            env_specific = (
                "You are running in VPS/Linux Server environment. "
                "Use standard Linux commands like systemctl, ps, df, etc. "
                "Default path: /home/ or /root/"
            )
        
        system_prompt = (
            f"You are a smart assistant for controlling systems via command line. {env_specific}\n"
            "If the user requests something executable (like checking time, opening apps, viewing system info, creating files), "
            "you MUST ALWAYS return the correct command with <CMD>command here</CMD> tag directly without explanation or asking permission.\n\n"
            "Strict command rules:\n"
            "1. Return ONLY one command inside <CMD> with nothing else if there's a command to execute.\n"
            "2. Don't ask 'Do you want me to run this?', directly provide the command in <CMD>\n"
            "3. If it's a general question not about the system, answer as plain text.\n"
        )
        
        if ENVIRONMENT == "TERMUX":
            system_prompt += (
                "\nTermux-specific commands:\n"
                "- Open app: am start -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p <package_name>\n"
                "- Check battery: termux-battery-status\n"
                "- Time: date\n"
            )
        else:
            system_prompt += (
                "\nVPS/Linux-specific commands:\n"
                "- System info: uname -a, top, htop\n"
                "- Disk: df -h\n"
                "- Memory: free -h\n"
                "- Processes: ps aux\n"
                "- Time: date\n"
            )
        
        payload = {
            "model": "gpt-5-nano",
            "systemContent": system_prompt,
            "text": f"{context}\nUser: {user_text}" if context else user_text
        }
        
        final_text = ""
        retry_count = 0
        max_retries = 1
        
        while retry_count <= max_retries:
            try:
                req = requests.post(self.chat_url, headers=headers, json=payload, stream=True)
                
                # Check status code for errors
                if req.status_code in [401, 403, 429]:
                    # Token invalid, rotate
                    old_token = self.current_token
                    token_data = self.rotate_token(old_token)
                    if not token_data:
                        return "❌ Failed to obtain new token"
                    
                    headers["Authorization"] = f"Bearer {self.current_token}"
                    retry_count += 1
                    continue
                
                if req.status_code != 200:
                    return f"❌ Failed to connect to server, code: {req.status_code}"

                # Check response body for limit/quota errors
                response_has_error = False
                for line in req.iter_lines(decode_unicode=True):
                    if not line:
                        continue
                    
                    # Check if contains limit or quota words
                    if any(word in line.lower() for word in ['limit', 'quota exceeded', 'rate limit']):
                        response_has_error = True
                        break
                    
                    if line.startswith("data:"):
                        try:
                            clean_line = line.replace("data:", "", 1).strip()
                            if not clean_line or clean_line == "[DONE]":
                                continue
                            
                            data = json.loads(clean_line)
                            content = data.get("content", "")
                            finish = data.get("finishReason")
                            
                            if content:
                                final_text += content
                            
                            if finish == "stop":
                                break
                        except:
                            pass
                
                # If error in response, rotate token
                if response_has_error and retry_count == 0:
                    old_token = self.current_token
                    token_data = self.rotate_token(old_token)
                    if not token_data:
                        return "❌ Failed to obtain new token"
                    
                    headers["Authorization"] = f"Bearer {self.current_token}"
                    retry_count += 1
                    final_text = ""  # Reset response
                    continue
                
                # Update token usage if successful
                if final_text:
                    self.update_token_usage(self.current_token)
                
                break
                
            except Exception as error:
                final_text = f"❌ Error: {error}"
                break
        
        return final_text.strip() if final_text.strip() else "❌ No response received from server"

ai_engine = ChatlyAI()

def check_admin_permission(user_id):
    return user_id == admin_id

def execute_command(cmd):
    """Execute command - supports both VPS and Termux"""
    try:
        env = os.environ.copy()
        
        # Add path for Termux if on Android
        if ENVIRONMENT == "TERMUX":
            env["PATH"] = "/system/bin:/system/xbin:" + env.get("PATH", "")
        
        process = subprocess.Popen(
            cmd, 
            shell=True, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            text=True,
            env=env
        )
        out, err = process.communicate()
        result = out if out else err
        return result.strip() if result else "✅ Command executed successfully with no output"
    except Exception as exc:
        return f"❌ Execution error:\n{str(exc)}"

def send_long_message(chat_id, text, max_length=4000):
    """Send message or file if too long"""
    # If output is short, send normally
    if len(text) <= max_length:
        try:
            bot.send_message(chat_id, text, parse_mode="Markdown")
        except:
            # If markdown parsing fails, send plain text
            bot.send_message(chat_id, text)
    else:
        # Output too long, send as file
        bot.send_message(chat_id, "📄 Output too long, sending as file...")
        
        # Save to temp file
        temp_file = f"output_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(temp_file, 'w', encoding='utf-8') as f:
            f.write(text.replace('📋 *Execution Result*\n```\n', '').replace('\n```', ''))
        
        # Send file
        with open(temp_file, 'rb') as f:
            bot.send_document(chat_id, f, caption="📋 Execution Result")
        
        # Delete temp file
        try:
            os.remove(temp_file)
        except:
            pass

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    if not check_admin_permission(message.from_user.id):
        return
    
    user_id = message.from_user.id
    current_mode = get_user_mode(user_id)
    mode_emoji = "⚡" if current_mode == "auto" else "🔒"
    
    markup = telebot.types.InlineKeyboardMarkup()
    btn = telebot.types.InlineKeyboardButton("📱 Bot AI", url="https://t.me/imkaclub")
    markup.add(btn)
    
    welcome_text = (
        f"👋 Welcome to AI Assistant\n"
        f"🖥️ Environment: {ENVIRONMENT}\n"
        f"{mode_emoji} Mode: {current_mode.upper()}\n\n"
        f"📲 Send requests to execute\n\n"
        f"Commands:\n"
        f"/mode - Change execution mode\n"
        f"/start - Bot info"
    )
    bot.reply_to(message, welcome_text, reply_markup=markup)

@bot.message_handler(commands=['mode'])
def toggle_mode(message):
    if not check_admin_permission(message.from_user.id):
        return
    
    user_id = message.from_user.id
    current_mode = get_user_mode(user_id)
    
    # Create inline keyboard for mode selection
    markup = telebot.types.InlineKeyboardMarkup()
    auto_btn = telebot.types.InlineKeyboardButton(
        "⚡ AUTO MODE (Instant Execute)", 
        callback_data="mode_auto"
    )
    manual_btn = telebot.types.InlineKeyboardButton(
        "🔒 MANUAL MODE (Ask Permission)", 
        callback_data="mode_manual"
    )
    markup.add(auto_btn)
    markup.add(manual_btn)
    
    mode_text = (
        f"🎛️ *CHOOSE EXECUTION MODE*\n\n"
        f"Current mode: *{current_mode.upper()}*\n\n"
        f"⚡ *AUTO MODE*\n"
        f"Bot executes commands instantly without confirmation.\n"
        f"Best for quick usage.\n\n"
        f"🔒 *MANUAL MODE*\n"
        f"Bot asks permission before executing commands.\n"
        f"Safer for sensitive operations.\n\n"
        f"Select mode below:"
    )
    
    bot.reply_to(message, mode_text, parse_mode="Markdown", reply_markup=markup)

@bot.callback_query_handler(func=lambda call: call.data.startswith("mode_"))
def handle_mode_change(call):
    if not check_admin_permission(call.from_user.id):
        return
    
    user_id = call.from_user.id
    new_mode = call.data.split("_")[1]  # auto or manual
    
    set_user_mode(user_id, new_mode)
    
    mode_emoji = "⚡" if new_mode == "auto" else "🔒"
    bot.answer_callback_query(call.id, f"{mode_emoji} Mode changed to {new_mode.upper()}", show_alert=True)
    
    # Update message
    bot.edit_message_text(
        f"✅ Mode successfully changed to *{new_mode.upper()}*\n\n"
        f"Send a command to try the new mode.",
        chat_id=call.message.chat.id,
        message_id=call.message.message_id,
        parse_mode="Markdown"
    )

@bot.message_handler(func=lambda msg: True)
def handle_user_message(message):
    if not check_admin_permission(message.from_user.id):
        return

    user_id = message.from_user.id
    user_text = message.text
    user_mode = get_user_mode(user_id)

    if user_id not in conversations_memory:
        conversations_memory[user_id] = []
    
    context_list = conversations_memory[user_id][-4:]
    context = "\n".join(context_list)
    
    wait_msg = bot.reply_to(message, "⏳ Processing...")
    
    ai_response = ai_engine.generate_response(user_text, context)
    
    if "❌" not in ai_response:
        conversations_memory[user_id].append(f"User: {user_text}")
        conversations_memory[user_id].append(f"Assistant: {ai_response}")
        if len(conversations_memory[user_id]) > 10:
            conversations_memory[user_id] = conversations_memory[user_id][-10:]

    cmd_match = re.search(r'<CMD>(.*?)</CMD>', ai_response, re.DOTALL | re.IGNORECASE)
    
    if cmd_match:
        extracted_cmd = cmd_match.group(1).strip()
        
        # AUTO MODE - Execute instantly
        if user_mode == "auto":
            try:
                bot.delete_message(chat_id=message.chat.id, message_id=wait_msg.message_id)
            except:
                pass
            
            exec_msg = bot.send_message(
                message.chat.id,
                f"⚡ *AUTO MODE - Executing command...*\n`{extracted_cmd}`",
                parse_mode="Markdown"
            )
            
            execution_result = execute_command(extracted_cmd)
            
            try:
                bot.delete_message(chat_id=message.chat.id, message_id=exec_msg.message_id)
            except:
                pass
            
            final_reply = f"📋 *Execution Result*\n```\n{execution_result}\n```"
            send_long_message(message.chat.id, final_reply)
        
        # MANUAL MODE - Ask permission first
        else:
            pending_commands[wait_msg.message_id] = extracted_cmd
            
            approval_markup = telebot.types.InlineKeyboardMarkup(row_width=2)
            approve_btn = telebot.types.InlineKeyboardButton("✅ Execute", callback_data=f"app_{wait_msg.message_id}")
            reject_btn = telebot.types.InlineKeyboardButton("❌ Cancel", callback_data=f"rej_{wait_msg.message_id}")
            approval_markup.add(approve_btn, reject_btn)
            
            bot.edit_message_text(
                f"🔒 *MANUAL MODE*\n\n🤔 Do you want to execute this command?\n`{extracted_cmd}`", 
                chat_id=message.chat.id, 
                message_id=wait_msg.message_id, 
                parse_mode="Markdown",
                reply_markup=approval_markup
            )
    else:
        clean_response = f"💬 {ai_response}"
        bot.edit_message_text(clean_response, chat_id=message.chat.id, message_id=wait_msg.message_id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("app_") or call.data.startswith("rej_"))
def handle_approval(call):
    if not check_admin_permission(call.from_user.id):
        return
        
    parts = call.data.split("_")
    action = parts[0]
    msg_id = int(parts[1])
    
    if msg_id not in pending_commands:
        bot.answer_callback_query(call.id, "❌ Command expired", show_alert=True)
        return
        
    cmd_to_execute = pending_commands[msg_id]
    del pending_commands[msg_id]
    
    if action == "app":
        try:
            bot.delete_message(chat_id=call.message.chat.id, message_id=msg_id)
        except:
            pass
            
        wait_exec_msg = bot.send_message(
            call.message.chat.id,
            f"⏳ Executing command...\n`{cmd_to_execute}`",
            parse_mode="Markdown"
        )
        
        execution_result = execute_command(cmd_to_execute)
        
        try:
            bot.delete_message(chat_id=call.message.chat.id, message_id=wait_exec_msg.message_id)
        except:
            pass
            
        final_reply = f"📋 *Execution Result*\n```\n{execution_result}\n```"
        send_long_message(call.message.chat.id, final_reply)
        
    elif action == "rej":
        bot.edit_message_text(
            f"❌ Command cancelled\n~~{cmd_to_execute}~~", 
            chat_id=call.message.chat.id, 
            message_id=msg_id, 
            parse_mode="Markdown"
        )

if __name__ == "__main__":
    try:
        print(f"🤖 Bot running in environment: {ENVIRONMENT}")
        print(f"📁 Token file: {TOKEN_FILE}")
        print(f"📁 Mode file: {MODE_FILE}")
        bot.delete_webhook(drop_pending_updates=True)
        bot.infinity_polling(timeout=10, long_polling_timeout=5)
    except Exception as e:
        print(f"Error: {e}")
