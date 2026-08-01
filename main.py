"""
API Wrapper untuk ChatlyAI - Compatible dengan OpenAI Format
Tetap pakai reverse engineering ChatlyAI dengan token rotation
"""

from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import requests
import json
import os
import random
import string
import time
import uuid
from datetime import datetime

app = FastAPI(title="ChatlyAI Wrapper API")

# CORS middleware - allow all
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Config
TOKEN_FILE = "chatly_tokens.json"
MAX_TOKENS = 5
DEFAULT_MODEL = "gpt-4o-mini"
ACTUAL_MODEL = "gpt-5-nano"  # Model asli di ChatlyAI (bisa diganti: gpt-3.5-turbo, gpt-4, gpt-4o, gpt-4o-mini, gpt-5-nano)

# API KEY VALIDATION
VALID_API_KEY = "sk-chatly-free-unlimited-key-12345"  # API key khusus untuk Crush

# Model mapping - semua request akan diarahkan ke ACTUAL_MODEL
MODEL_MAPPING = {
    "mixtral-wrapper": "gpt-5-nano",
    "gpt-3.5-turbo": "gpt-3.5-turbo",
    "gpt-4": "gpt-4",
    "gpt-4o": "gpt-4o",
    "gpt-4o-mini": "gpt-4o-mini",
    "gpt-5-nano": "gpt-5-nano",
    "code-davinci-002": "gpt-4o",  # Codex → map to gpt-4o
    "code-cushman-001": "gpt-3.5-turbo"  # Codex → map to gpt-3.5-turbo
}

# ========================
# TOKEN ROTATION SYSTEM
# ========================

class ChatlyTokenManager:
    def __init__(self):
        self.signup_url = "https://chatlyapp.ai/api/v1/signup/"
        self.chat_url = "https://chatlyapp.ai/api/v1/chats"
        self.current_token = None

    def load_tokens(self):
        """Load token list dari file"""
        if os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, 'r') as f:
                    return json.load(f)
            except:
                return []
        return []

    def save_tokens(self, tokens):
        """Simpan token list ke file"""
        with open(TOKEN_FILE, 'w') as f:
            json.dump(tokens, f, indent=2)

    def generate_random_email(self):
        """Generate email random untuk signup"""
        random_str = ''.join(random.choices(string.ascii_lowercase + string.digits, k=10))
        return f"{random_str}@temp.com"

    def signup_new_account(self):
        """Signup akun baru dan return token"""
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
        """Ambil token yang valid, atau buat baru jika perlu"""
        tokens = self.load_tokens()
        
        # Jika ada token lama, coba pakai yang paling lama digunakan
        if tokens:
            # Sort berdasarkan last_used (yang paling lama di depan)
            tokens.sort(key=lambda x: x.get('last_used', ''))
            token_data = tokens[0]
            self.current_token = token_data['token']
            return token_data
        
        # Tidak ada token, buat baru
        new_token_data = self.signup_new_account()
        if new_token_data:
            self.current_token = new_token_data['token']
            tokens = [new_token_data]
            self.save_tokens(tokens)
            return new_token_data
        
        return None

    def rotate_token(self, failed_token):
        """Rotate token: hapus yang gagal, signup baru jika perlu"""
        tokens = self.load_tokens()
        
        # Hapus token yang failed
        tokens = [t for t in tokens if t['token'] != failed_token]
        
        # Cari token lain yang masih ada
        if tokens:
            tokens[0]['last_used'] = datetime.now().isoformat()
            self.save_tokens(tokens)
            self.current_token = tokens[0]['token']
            return tokens[0]
        
        # Tidak ada token lain, signup baru
        new_token_data = self.signup_new_account()
        if new_token_data:
            self.current_token = new_token_data['token']
            tokens = [new_token_data]
            self.save_tokens(tokens)
            return new_token_data
        
        return None

    def update_token_usage(self, token):
        """Update waktu penggunaan terakhir token"""
        tokens = self.load_tokens()
        for t in tokens:
            if t['token'] == token:
                t['last_used'] = datetime.now().isoformat()
                break
        
        # Jaga maksimal token di pool
        if len(tokens) > MAX_TOKENS:
            tokens = tokens[-MAX_TOKENS:]
        
        self.save_tokens(tokens)

# Instance global
token_manager = ChatlyTokenManager()

# ========================
# PYDANTIC MODELS
# ========================

class Message(BaseModel):
    role: str  # system, user, assistant
    content: str

class ChatCompletionRequest(BaseModel):
    model: str = DEFAULT_MODEL
    messages: List[Message]
    stream: Optional[bool] = False
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 2048
    tools: Optional[List[Dict[str, Any]]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "model": "gpt-4o-mini",
                "messages": [
                    {"role": "user", "content": "Hello, how are you?"}
                ],
                "stream": False,
                "temperature": 0.7,
                "max_tokens": 2048
            }
        }

# ========================
# API KEY VALIDATION
# ========================

def validate_api_key(authorization: str = Header(None)):
    """Validate API key from Authorization header"""
    if not authorization:
        # No auth header = allow (for backward compatibility)
        return None
    
    # Extract token from "Bearer TOKEN" format
    if authorization.startswith("Bearer "):
        token = authorization[7:]
    else:
        token = authorization
    
    # Accept any key that starts with "sk-chatly" or exact match
    if token == VALID_API_KEY or token.startswith("sk-chatly"):
        return token
    
    # For other keys, just warn but allow
    print(f"Warning: Unknown API key format: {token[:20]}...")
    return token

# ========================
# HELPER FUNCTIONS
# ========================

def convert_messages_to_text(messages: List[Message]) -> tuple:
    """Convert OpenAI messages format ke text untuk ChatlyAI"""
    # Ambil system message jika ada
    system_content = ""
    user_messages = []
    
    for msg in messages:
        # Validate role
        if msg.role not in ["system", "user", "assistant"]:
            raise HTTPException(status_code=400, detail=f"Invalid role: {msg.role}. Must be 'system', 'user', or 'assistant'")
        
        # Validate content not empty
        if not msg.content or msg.content.strip() == "" or msg.content == "string":
            raise HTTPException(status_code=400, detail="Message content cannot be empty")
        
        if msg.role == "system":
            system_content = msg.content
        elif msg.role == "user":
            user_messages.append(f"User: {msg.content}")
        elif msg.role == "assistant":
            user_messages.append(f"Assistant: {msg.content}")
    
    # Harus ada minimal 1 user message
    if not user_messages:
        raise HTTPException(status_code=400, detail="At least one user message is required")
    
    # Gabungkan semua
    context = "\n".join(user_messages[:-1]) if len(user_messages) > 1 else ""
    current_query = user_messages[-1].replace("User: ", "") if user_messages else ""
    
    return system_content, context, current_query

def create_chunk_response(chunk_id: str, content: str = "", finish_reason: str = None, role: str = None):
    """Buat response chunk format OpenAI"""
    delta = {}
    if role:
        delta["role"] = role
    if content:
        delta["content"] = content
    if finish_reason:
        delta["finish_reason"] = finish_reason
    
    chunk = {
        "id": chunk_id,
        "object": "chat.completion.chunk",
        "created": int(time.time()),
        "model": DEFAULT_MODEL,
        "choices": [{
            "index": 0,
            "delta": delta,
            "finish_reason": finish_reason
        }]
    }
    return chunk

def create_completion_response(completion_id: str, content: str):
    """Buat response non-streaming format OpenAI"""
    return {
        "id": completion_id,
        "object": "chat.completion",
        "created": int(time.time()),
        "model": DEFAULT_MODEL,
        "choices": [{
            "index": 0,
            "message": {
                "role": "assistant",
                "content": content
            },
            "finish_reason": "stop"
        }],
        "usage": {
            "prompt_tokens": 0,
            "completion_tokens": 0,
            "total_tokens": 0
        }
    }

# ========================
# CHATLY AI CALL
# ========================

def call_chatly_streaming(system_prompt: str, context: str, query: str, model: str = None):
    """Call ChatlyAI dengan streaming"""
    # Ambil token valid
    token_data = token_manager.get_valid_token()
    if not token_data:
        raise HTTPException(status_code=500, detail="Failed to get ChatlyAI token")
    
    headers = {
        "User-Agent": "okhttp/4.12.0",
        "Accept-Encoding": "gzip",
        "Authorization": f"Bearer {token_manager.current_token}",
        "Content-Type": "application/json; charset=UTF-8"
    }
    
    # Build text input
    if context:
        full_text = f"{context}\nUser: {query}"
    else:
        full_text = query
    
    # Use provided model or default
    actual_model = model if model else ACTUAL_MODEL
    
    payload = {
        "model": actual_model,
        "systemContent": system_prompt if system_prompt else "You are a helpful AI assistant.",
        "text": full_text
    }
    
    retry_count = 0
    max_retries = 1
    chunk_id = f"chatcmpl-{uuid.uuid4().hex[:8]}"
    
    while retry_count <= max_retries:
        try:
            req = requests.post(token_manager.chat_url, headers=headers, json=payload, stream=True)
            
            # Cek status code untuk error
            if req.status_code in [401, 403, 429]:
                # Token invalid, rotate
                old_token = token_manager.current_token
                token_data = token_manager.rotate_token(old_token)
                if not token_data:
                    raise HTTPException(status_code=500, detail="Failed to rotate token")
                
                headers["Authorization"] = f"Bearer {token_manager.current_token}"
                retry_count += 1
                continue
            
            if req.status_code == 400:
                # Bad request
                try:
                    error_data = req.json()
                    error_msg = error_data.get("error", {}).get("message", "Invalid request")
                except:
                    error_msg = "Invalid request format. Check your messages content and role."
                raise HTTPException(status_code=400, detail=error_msg)
            
            if req.status_code != 200:
                raise HTTPException(status_code=req.status_code, detail=f"ChatlyAI error: {req.status_code}")
            
            # Yield role first
            yield f"data: {json.dumps(create_chunk_response(chunk_id, role='assistant'))}\n\n"
            
            # Stream response
            response_has_error = False
            full_content = ""
            
            for line in req.iter_lines(decode_unicode=True):
                if not line:
                    continue
                
                # Cek jika ada kata limit atau quota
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
                            full_content += content
                            # Yield content chunk
                            yield f"data: {json.dumps(create_chunk_response(chunk_id, content=content))}\n\n"
                        
                        if finish == "stop":
                            break
                    except:
                        pass
            
            # Jika ada error di response, rotate token
            if response_has_error and retry_count == 0:
                old_token = token_manager.current_token
                token_data = token_manager.rotate_token(old_token)
                if not token_data:
                    raise HTTPException(status_code=500, detail="Failed to rotate token")
                
                headers["Authorization"] = f"Bearer {token_manager.current_token}"
                retry_count += 1
                continue
            
            # Update token usage jika berhasil
            if full_content:
                token_manager.update_token_usage(token_manager.current_token)
            
            # Yield finish
            yield f"data: {json.dumps(create_chunk_response(chunk_id, finish_reason='stop'))}\n\n"
            yield "data: [DONE]\n\n"
            break
            
        except Exception as error:
            raise HTTPException(status_code=500, detail=f"Error: {str(error)}")

def call_chatly_non_streaming(system_prompt: str, context: str, query: str, model: str = None):
    """Call ChatlyAI tanpa streaming"""
    # Ambil token valid
    token_data = token_manager.get_valid_token()
    if not token_data:
        raise HTTPException(status_code=500, detail="Failed to get ChatlyAI token")
    
    headers = {
        "User-Agent": "okhttp/4.12.0",
        "Accept-Encoding": "gzip",
        "Authorization": f"Bearer {token_manager.current_token}",
        "Content-Type": "application/json; charset=UTF-8"
    }
    
    # Build text input
    if context:
        full_text = f"{context}\nUser: {query}"
    else:
        full_text = query
    
    # Use provided model or default
    actual_model = model if model else ACTUAL_MODEL
    
    payload = {
        "model": actual_model,
        "systemContent": system_prompt if system_prompt else "You are a helpful AI assistant.",
        "text": full_text
    }
    
    retry_count = 0
    max_retries = 1
    
    while retry_count <= max_retries:
        try:
            req = requests.post(token_manager.chat_url, headers=headers, json=payload, stream=True)
            
            # Cek status code untuk error
            if req.status_code in [401, 403, 429]:
                # Token invalid, rotate
                old_token = token_manager.current_token
                token_data = token_manager.rotate_token(old_token)
                if not token_data:
                    raise HTTPException(status_code=500, detail="Failed to rotate token")
                
                headers["Authorization"] = f"Bearer {token_manager.current_token}"
                retry_count += 1
                continue
            
            if req.status_code == 400:
                # Bad request
                try:
                    error_data = req.json()
                    error_msg = error_data.get("error", {}).get("message", "Invalid request")
                except:
                    error_msg = "Invalid request format. Check your messages content and role."
                raise HTTPException(status_code=400, detail=error_msg)
            
            if req.status_code != 200:
                raise HTTPException(status_code=req.status_code, detail=f"ChatlyAI error: {req.status_code}")
            
            # Collect response
            response_has_error = False
            full_content = ""
            
            for line in req.iter_lines(decode_unicode=True):
                if not line:
                    continue
                
                # Cek jika ada kata limit atau quota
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
                            full_content += content
                        
                        if finish == "stop":
                            break
                    except:
                        pass
            
            # Jika ada error di response, rotate token
            if response_has_error and retry_count == 0:
                old_token = token_manager.current_token
                token_data = token_manager.rotate_token(old_token)
                if not token_data:
                    raise HTTPException(status_code=500, detail="Failed to rotate token")
                
                headers["Authorization"] = f"Bearer {token_manager.current_token}"
                retry_count += 1
                continue
            
            # Update token usage jika berhasil
            if full_content:
                token_manager.update_token_usage(token_manager.current_token)
            
            completion_id = f"chatcmpl-{uuid.uuid4().hex[:8]}"
            return create_completion_response(completion_id, full_content)
            
        except Exception as error:
            raise HTTPException(status_code=500, detail=f"Error: {str(error)}")

# ========================
# API ENDPOINTS
# ========================

@app.get("/")
async def root():
    """Health check"""
    return {
        "status": "ok",
        "service": "ChatlyAI Wrapper API",
        "endpoints": {
            "chat": "/v1/chat/completions",
            "models": "/v1/models"
        }
    }

@app.get("/v1/models")
async def list_models():
    """List available models - OpenAI compatible"""
    models = [
        "gpt-3.5-turbo",
        "gpt-4",
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-5-nano",
        "code-davinci-002",  # Codex
        "code-cushman-001",  # Codex
        DEFAULT_MODEL
    ]
    
    return {
        "object": "list",
        "data": [
            {
                "id": model,
                "object": "model",
                "created": int(time.time()),
                "owned_by": "chatly-wrapper"
            }
            for model in models
        ]
    }

@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    api_key: str = Header(None, alias="Authorization")
):
    """
    Chat completions endpoint - OpenAI compatible
    Support streaming dan non-streaming
    """
    
    # Validate API key
    validate_api_key(api_key)
    
    # Map model name
    requested_model = request.model
    actual_model = MODEL_MAPPING.get(requested_model, ACTUAL_MODEL)
    
    # Convert messages
    system_prompt, context, query = convert_messages_to_text(request.messages)
    
    # Streaming response
    if request.stream:
        return StreamingResponse(
            call_chatly_streaming(system_prompt, context, query, model=actual_model),
            media_type="text/event-stream"
        )
    
    # Non-streaming response
    else:
        result = call_chatly_non_streaming(system_prompt, context, query, model=actual_model)
        return JSONResponse(content=result)

# ========================
# MAIN
# ========================

if __name__ == "__main__":
    import uvicorn
    
    print("=" * 50)
    print("🚀 ChatlyAI Wrapper API")
    print("=" * 50)
    print(f"📁 Token file: {TOKEN_FILE}")
    print(f"🔄 Max tokens pool: {MAX_TOKENS}")
    print(f"🎯 Default model: {DEFAULT_MODEL}")
    print(f"🔗 Actual model: {ACTUAL_MODEL}")
    print("=" * 50)
    print("\n⚡ Starting server...")
    print("📡 API akan berjalan di: http://0.0.0.0:8000")
    print("📋 Docs: http://0.0.0.0:8000/docs")
    print("\n✅ Siap menerima request!\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8000)
