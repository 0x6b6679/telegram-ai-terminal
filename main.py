"""
API Wrapper for ChatlyAI - OpenAI Format Compatible
Uses reverse engineered ChatlyAI with token rotation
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
ACTUAL_MODEL = "gpt-5-nano"  # Actual model in ChatlyAI (can be changed: gpt-3.5-turbo, gpt-4, gpt-4o, gpt-4o-mini, gpt-5-nano)

# API KEY VALIDATION
VALID_API_KEY = "sk-chatly-free-unlimited-key-12345"  # Custom API key for authentication

# Model mapping - all requests will be routed to ACTUAL_MODEL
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

# Global instance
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
        raise HTTPException(status_code=401, detail="Missing Authorization header")
    
    # Extract token from "Bearer <token>" format
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization format. Use 'Bearer <token>'")
    
    api_key = authorization.replace("Bearer ", "").strip()
    
    # Validate against allowed API key
    if api_key != VALID_API_KEY:
        raise HTTPException(status_code=401, detail="Invalid API key")
    
    return api_key

# ========================
# CHATLY API FUNCTIONS
# ========================

def call_chatly_api(messages: List[Message], model: str = ACTUAL_MODEL, stream: bool = False):
    """Call ChatlyAI API with token rotation"""
    
    # Get valid token
    token_data = token_manager.get_valid_token()
    if not token_data:
        raise HTTPException(status_code=500, detail="Failed to obtain ChatlyAI token")
    
    # Map model if needed
    chatly_model = MODEL_MAPPING.get(model, ACTUAL_MODEL)
    
    # Prepare headers
    headers = {
        "User-Agent": "okhttp/4.12.0",
        "Accept-Encoding": "gzip",
        "Authorization": f"Bearer {token_manager.current_token}",
        "Content-Type": "application/json; charset=UTF-8"
    }
    
    # Build system content and user text
    system_content = ""
    user_text = ""
    
    for msg in messages:
        if msg.role == "system":
            system_content += msg.content + "\n"
        elif msg.role == "user":
            user_text += msg.content + "\n"
        elif msg.role == "assistant":
            user_text += f"Assistant: {msg.content}\n"
    
    payload = {
        "model": chatly_model,
        "systemContent": system_content.strip(),
        "text": user_text.strip()
    }
    
    max_retries = 1
    retry_count = 0
    
    while retry_count <= max_retries:
        try:
            req = requests.post(token_manager.chat_url, headers=headers, json=payload, stream=True, timeout=30)
            
            # Check for errors
            if req.status_code in [401, 403, 429]:
                old_token = token_manager.current_token
                token_data = token_manager.rotate_token(old_token)
                if not token_data:
                    raise HTTPException(status_code=500, detail="Failed to rotate token")
                
                headers["Authorization"] = f"Bearer {token_manager.current_token}"
                retry_count += 1
                continue
            
            if req.status_code != 200:
                raise HTTPException(status_code=req.status_code, detail=f"ChatlyAI API error: {req.status_code}")
            
            # Update token usage
            token_manager.update_token_usage(token_manager.current_token)
            
            return req
            
        except requests.exceptions.RequestException as e:
            raise HTTPException(status_code=500, detail=f"Request failed: {str(e)}")
    
    raise HTTPException(status_code=500, detail="Max retries exceeded")

# ========================
# STREAMING HELPER
# ========================

async def stream_chatly_response(chatly_request):
    """Stream ChatlyAI response in OpenAI SSE format"""
    
    completion_id = f"chatcmpl-{uuid.uuid4().hex[:8]}"
    created_at = int(time.time())
    
    try:
        for line in chatly_request.iter_lines(decode_unicode=True):
            if not line:
                continue
            
            if line.startswith("data:"):
                clean_line = line.replace("data:", "", 1).strip()
                if not clean_line or clean_line == "[DONE]":
                    # Send final [DONE]
                    yield "data: [DONE]\n\n"
                    break
                
                try:
                    data = json.loads(clean_line)
                    content = data.get("content", "")
                    finish_reason = data.get("finishReason", None)
                    
                    # Format as OpenAI streaming response
                    chunk = {
                        "id": completion_id,
                        "object": "chat.completion.chunk",
                        "created": created_at,
                        "model": DEFAULT_MODEL,
                        "choices": [
                            {
                                "index": 0,
                                "delta": {"content": content} if content else {},
                                "finish_reason": "stop" if finish_reason == "stop" else None
                            }
                        ]
                    }
                    
                    yield f"data: {json.dumps(chunk)}\n\n"
                    
                    if finish_reason == "stop":
                        yield "data: [DONE]\n\n"
                        break
                        
                except json.JSONDecodeError:
                    continue
                    
    except Exception as e:
        error_chunk = {
            "error": {
                "message": str(e),
                "type": "server_error"
            }
        }
        yield f"data: {json.dumps(error_chunk)}\n\n"

# ========================
# API ENDPOINTS
# ========================

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "online",
        "service": "ChatlyAI Wrapper API",
        "version": "1.0.0",
        "endpoints": {
            "chat": "/v1/chat/completions",
            "models": "/v1/models"
        }
    }

@app.get("/v1/models")
async def list_models(api_key: str = Header(None, alias="Authorization")):
    """List available models (OpenAI compatible)"""
    validate_api_key(api_key)
    
    return {
        "object": "list",
        "data": [
            {"id": "gpt-3.5-turbo", "object": "model", "owned_by": "chatly"},
            {"id": "gpt-4", "object": "model", "owned_by": "chatly"},
            {"id": "gpt-4o", "object": "model", "owned_by": "chatly"},
            {"id": "gpt-4o-mini", "object": "model", "owned_by": "chatly"},
            {"id": "gpt-5-nano", "object": "model", "owned_by": "chatly"},
            {"id": "code-davinci-002", "object": "model", "owned_by": "chatly"},
            {"id": "code-cushman-001", "object": "model", "owned_by": "chatly"}
        ]
    }

@app.post("/v1/chat/completions")
async def chat_completions(
    request: ChatCompletionRequest,
    api_key: str = Header(None, alias="Authorization")
):
    """OpenAI-compatible chat completions endpoint"""
    validate_api_key(api_key)
    
    try:
        chatly_request = call_chatly_api(
            messages=request.messages,
            model=request.model,
            stream=request.stream
        )
        
        if request.stream:
            # Return streaming response
            return StreamingResponse(
                stream_chatly_response(chatly_request),
                media_type="text/event-stream"
            )
        else:
            # Collect full response
            full_text = ""
            for line in chatly_request.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data:"):
                    continue
                
                clean_line = line.replace("data:", "", 1).strip()
                if not clean_line or clean_line == "[DONE]":
                    break
                
                try:
                    data = json.loads(clean_line)
                    content = data.get("content", "")
                    if content:
                        full_text += content
                except:
                    pass
            
            # Return non-streaming response
            return {
                "id": f"chatcmpl-{uuid.uuid4().hex[:8]}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": request.model,
                "choices": [
                    {
                        "index": 0,
                        "message": {
                            "role": "assistant",
                            "content": full_text.strip()
                        },
                        "finish_reason": "stop"
                    }
                ],
                "usage": {
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0
                }
            }
            
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ========================
# RUN SERVER
# ========================

if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting ChatlyAI Wrapper API...")
    print(f"📡 Server: http://0.0.0.0:8000")
    print(f"📋 Docs: http://0.0.0.0:8000/docs")
    print(f"🔑 API Key: {VALID_API_KEY}")
    uvicorn.run(app, host="0.0.0.0", port=8000)
