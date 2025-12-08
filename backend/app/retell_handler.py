import json
from fastapi import WebSocket, WebSocketDisconnect
from openai import AsyncOpenAI
from sqlalchemy import select, desc
from app.config import get_settings
from app.database import get_session_maker
from app.models import AgentConfig

# Lazy initialization for OpenAI client
_openai_client = None

# Default system prompt - used when no config exists in database
DEFAULT_SYSTEM_PROMPT = "You are a helpful logistics assistant."


def get_openai_client() -> AsyncOpenAI:
    """Get or create the OpenAI async client."""
    global _openai_client
    if _openai_client is None:
        settings = get_settings()
        _openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _openai_client


async def get_latest_system_prompt() -> str:
    """Fetch the latest system prompt from database."""
    try:
        session_maker = get_session_maker()
        async with session_maker() as session:
            result = await session.execute(
                select(AgentConfig).order_by(desc(AgentConfig.created_at)).limit(1)
            )
            config = result.scalar_one_or_none()
            if config:
                print(f"[Config] Using agent config: {config.agent_name}")
                return config.system_prompt
    except Exception as e:
        print(f"[Config] Error fetching config: {e}")
    
    print("[Config] Using default system prompt")
    return DEFAULT_SYSTEM_PROMPT


async def handle_retell_websocket(websocket: WebSocket, call_id: str):
    """
    Handle the Retell AI Custom LLM WebSocket protocol.
    
    Protocol flow:
    1. Receive 'config' message with call details
    2. Receive 'response_required' or 'reminder_required' with transcript
    3. Send 'response' messages back with agent's reply
    """
    await websocket.accept()
    
    # Fetch the latest system prompt from database
    system_prompt = await get_latest_system_prompt()
    
    # Conversation history for context
    conversation_history = [
        {"role": "system", "content": system_prompt}
    ]
    
    # Response ID counter - must be tracked per interaction
    response_id = 0
    
    print(f"[Retell] WebSocket connected for call_id: {call_id}")
    
    try:
        while True:
            # Receive message from Retell
            data = await websocket.receive_text()
            message = json.loads(data)
            
            interaction_type = message.get("interaction_type")
            print(f"[Retell] Received: {interaction_type}")
            
            if interaction_type == "call_details":
                # Initial config message with call details
                # Contains call info, we can use this for context
                print(f"[Retell] Call details received for call_id: {call_id}")
                # No response needed for call_details - wait for first response_required
                
            elif interaction_type == "ping_pong":
                # Keepalive ping - respond with pong
                await websocket.send_json({
                    "response_type": "ping_pong",
                    "timestamp": message.get("timestamp")
                })
                
            elif interaction_type in ["response_required", "reminder_required"]:
                # User has spoken, we need to respond
                # Get response_id from message for tracking
                request_response_id = message.get("response_id", response_id)
                transcript = message.get("transcript", [])
                
                # Extract the latest user message
                if transcript:
                    # Get the last user utterance
                    user_text = extract_last_user_utterance(transcript)
                    if user_text:
                        print(f"[Retell] User said: {user_text}")
                        conversation_history.append({
                            "role": "user",
                            "content": user_text
                        })
                        
                        # Stream response from OpenAI
                        await stream_openai_response(
                            websocket,
                            conversation_history,
                            request_response_id
                        )
                        response_id = request_response_id + 1
                else:
                    # No transcript yet, might be a reminder
                    if interaction_type == "reminder_required":
                        await send_response(
                            websocket,
                            "Are you still there?",
                            request_response_id,
                            end_of_response=True
                        )
                        response_id = request_response_id + 1
                        
            elif interaction_type == "update_only":
                # Just an update, no response needed
                pass
                
    except WebSocketDisconnect:
        print(f"[Retell] WebSocket disconnected for call_id: {call_id}")
    except Exception as e:
        print(f"[Retell] Error in WebSocket handler: {e}")
        raise


def extract_last_user_utterance(transcript: list) -> str:
    """Extract the last user utterance from Retell transcript."""
    if not transcript:
        return ""
    
    # Transcript is a list of utterances
    # Find the last one from the user (role: "user" or "agent")
    for utterance in reversed(transcript):
        if utterance.get("role") == "user":
            return utterance.get("content", "")
    
    return ""


async def send_response(
    websocket: WebSocket, 
    content: str, 
    response_id: int,
    end_of_response: bool = False
):
    """Send a response message to Retell."""
    response = {
        "response_id": response_id,
        "content": content,
        "content_complete": end_of_response,
        "end_call": False
    }
    await websocket.send_json(response)
    print(f"[Retell] Sent: {content[:50]}... (complete={end_of_response})")


async def stream_openai_response(
    websocket: WebSocket, 
    conversation_history: list,
    response_id: int
):
    """Stream OpenAI response to Retell WebSocket."""
    try:
        client = get_openai_client()
        stream = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=conversation_history,
            stream=True,
            temperature=0.7,
            max_tokens=500
        )
        
        full_response = ""
        
        async for chunk in stream:
            if chunk.choices[0].delta.content:
                content = chunk.choices[0].delta.content
                full_response += content
                
                # Send each chunk to Retell
                await send_response(websocket, content, response_id, end_of_response=False)
        
        # Signal end of response
        await websocket.send_json({
            "response_id": response_id,
            "content": "",
            "content_complete": True,
            "end_call": False
        })
        
        # Add assistant response to history
        conversation_history.append({
            "role": "assistant",
            "content": full_response
        })
        
        print(f"[OpenAI] Full response: {full_response[:100]}...")
        
    except Exception as e:
        print(f"[OpenAI] Error streaming response: {e}")
        await send_response(
            websocket,
            "I apologize, I'm having trouble processing that. Could you repeat?",
            response_id,
            end_of_response=True
        )
