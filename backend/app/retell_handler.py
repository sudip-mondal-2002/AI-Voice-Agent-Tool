import json
from fastapi import WebSocket, WebSocketDisconnect
from openai import AsyncOpenAI
from sqlalchemy import select, desc
from app.config import get_settings
from app.database import get_session_maker
from app.models import AgentConfig

# Lazy initialization for OpenAI client
_openai_client = None

# In-memory cache for call metadata (call_id -> metadata)
# This stores driver_name and load_id from register-call endpoint
_call_metadata_cache: dict = {}

# Default system prompt - used when no config exists in database
DEFAULT_SYSTEM_PROMPT = """You are a friendly logistics dispatch assistant. 
You are calling {{driver_name}} about load {{load_id}}.

Start the conversation by greeting them by name: "Hi {{driver_name}}, this is Dispatch calling about load {{load_id}}."

Be conversational, helpful, and professional."""


def get_openai_client() -> AsyncOpenAI:
    """Get or create the OpenAI async client."""
    global _openai_client
    if _openai_client is None:
        settings = get_settings()
        _openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _openai_client


def store_call_metadata(call_id: str, driver_name: str, load_id: str):
    """Store call metadata for later retrieval in WebSocket handler."""
    _call_metadata_cache[call_id] = {
        "driver_name": driver_name,
        "load_id": load_id
    }
    print(f"[Cache] Stored metadata for call {call_id}: driver={driver_name}, load={load_id}")


def get_call_metadata(call_id: str) -> dict:
    """Retrieve call metadata from cache."""
    return _call_metadata_cache.get(call_id, {})


def clear_call_metadata(call_id: str):
    """Clear call metadata from cache."""
    if call_id in _call_metadata_cache:
        del _call_metadata_cache[call_id]
        print(f"[Cache] Cleared metadata for call {call_id}")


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


def inject_dynamic_variables(prompt: str, variables: dict) -> str:
    """
    Inject dynamic variables into the system prompt.
    Replaces {{variable_name}} placeholders with actual values.
    """
    for key, value in variables.items():
        placeholder = "{{" + key + "}}"
        prompt = prompt.replace(placeholder, str(value))
    return prompt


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
    
    # Get dynamic variables from cache (stored during register-call)
    cached_metadata = get_call_metadata(call_id)
    dynamic_vars = {
        "driver_name": cached_metadata.get("driver_name", "Driver"),
        "load_id": cached_metadata.get("load_id", "Unknown")
    }
    print(f"[Retell] Loaded metadata from cache: {dynamic_vars}")
    
    # Inject variables into system prompt and initialize conversation history
    final_prompt = inject_dynamic_variables(system_prompt, dynamic_vars)
    conversation_history = [
        {"role": "system", "content": final_prompt}
    ]
    
    # Response ID counter - must be tracked per interaction
    response_id = 0
    
    print(f"[Retell] WebSocket connected for call_id: {call_id}")
    
    # Send initial greeting immediately after connection
    initial_greeting = f"Hi {dynamic_vars['driver_name']}, this is Dispatch calling about load {dynamic_vars['load_id']}. How are you doing today?"
    await send_response(websocket, initial_greeting, response_id, end_of_response=True)
    conversation_history.append({
        "role": "assistant",
        "content": initial_greeting
    })
    response_id += 1
    print(f"[Retell] Sent initial greeting: {initial_greeting}")
    
    try:
        while True:
            # Receive message from Retell
            data = await websocket.receive_text()
            message = json.loads(data)
            
            interaction_type = message.get("interaction_type")
            
            # Debug: log first few messages fully
            if response_id < 2:
                print(f"[Retell] Full message: {json.dumps(message, indent=2)[:500]}")
            else:
                print(f"[Retell] Received: {interaction_type}")
            
            # Try to extract dynamic variables from any message that has call data
            call_data = message.get("call", {})
            if call_data and dynamic_vars["driver_name"] == "Driver":
                retell_llm_dynamic_variables = call_data.get("retell_llm_dynamic_variables", {})
                metadata = call_data.get("metadata", {})
                
                # Get variables from either source
                if retell_llm_dynamic_variables.get("driver_name") or metadata.get("driver_name"):
                    dynamic_vars["driver_name"] = (
                        retell_llm_dynamic_variables.get("driver_name") or 
                        metadata.get("driver_name") or 
                        "Driver"
                    )
                    dynamic_vars["load_id"] = (
                        retell_llm_dynamic_variables.get("load_id") or 
                        metadata.get("load_id") or 
                        "Unknown"
                    )
                    
                    # Inject variables into system prompt
                    final_prompt = inject_dynamic_variables(system_prompt, dynamic_vars)
                    conversation_history = [
                        {"role": "system", "content": final_prompt}
                    ]
                    
                    print(f"[Retell] Extracted vars - Driver: {dynamic_vars['driver_name']}, Load: {dynamic_vars['load_id']}")
            
            if interaction_type == "call_details":
                print(f"[Retell] Call details received")
                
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
        clear_call_metadata(call_id)
    except Exception as e:
        print(f"[Retell] Error in WebSocket handler: {e}")
        clear_call_metadata(call_id)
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
