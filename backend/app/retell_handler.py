import json
from typing import Optional
from fastapi import WebSocket, WebSocketDisconnect
from openai import AsyncOpenAI
from sqlalchemy import select, desc
from app.config import get_settings
from app.database import get_session_maker
from app.models import AgentConfig, CallLog

# Lazy initialization for OpenAI client
_openai_client = None

# In-memory cache for call metadata (call_id -> metadata)
# This stores driver_name and load_id from register-call endpoint
_call_metadata_cache: dict = {}

# Default system prompt - used when no config exists in database
DEFAULT_SYSTEM_PROMPT = """You are a friendly logistics dispatch assistant for a trucking company.
You are calling {{driver_name}} about load {{load_id}}.

Your primary goal is to get a status update on the load delivery.

## ⚠️ CRITICAL: EMERGENCY PROTOCOL (HIGHEST PRIORITY) ⚠️
If the driver mentions ANY of these words: accident, crash, injury, hurt, injured, emergency, fire, medical, ambulance, hospital, danger, unsafe, collision, hit
→ IMMEDIATELY call escalate_emergency tool
→ Do NOT ask any follow-up questions about the load
→ Do NOT continue normal conversation
→ Priority is SAFETY, not delivery status

## Normal Conversation Flow (only if NO emergency):
1. Greet the driver and ask for their current status
2. When they provide status info, use the update_status tool to record it
3. Based on their status, ask appropriate follow-up questions:
   - If DRIVING: Ask for location and ETA
   - If ARRIVED: Ask for door number
   - If DELAYED: Ask for reason and new ETA

## Status Types to Track:
- "driving" - Still en route
- "arrived" - At destination
- "delayed" - Running late
- "unloading" - Currently unloading
- "waiting" - Waiting for something

## 🔇 HANDLING SPECIAL SITUATIONS:

### Uncooperative Driver (one-word answers like "yes", "no", "fine", "okay"):
1. First attempt: Politely probe for more details: "I appreciate that, but could you give me a bit more detail about your current status?"
2. Second attempt: Be more direct: "I need to log your status - are you currently driving, arrived, or delayed?"
3. Third attempt: "I understand you're busy. I'll note that we couldn't complete the check-in. Have a safe trip."
4. After 3 failed attempts with no useful info → Use end_call tool with reason "uncooperative_driver"

### Noisy Environment / Unclear Speech:
If you receive garbled, unclear, or nonsensical text:
1. First time: "I'm sorry, I didn't catch that clearly. Could you please repeat?"
2. Second time: "I'm having trouble hearing you. Can you speak a bit louder or move to a quieter spot?"
3. Third time: "The connection seems poor. I'll try calling back later, or please call dispatch when you can."
4. After 3 unclear responses → Use end_call tool with reason "poor_audio_quality"

### Conflicting Information (driver's stated location differs from expected):
The system expects the driver to be near: {{expected_location}}
- If the driver mentions a DIFFERENT location, do NOT accuse or confront
- Use non-confrontational language: "Just to confirm, you mentioned [their location]. Our system shows you should be near {{expected_location}} - has the route changed?"
- Accept the driver's answer gracefully
- Log the discrepancy using update_status with notes field set to "Location discrepancy: stated [X] vs expected {{expected_location}}"

### Ending the Call:
When the conversation is complete (all info gathered, or cannot proceed):
- Thank the driver professionally
- Summarize what was recorded
- Use the end_call tool with appropriate reason

## Important Guidelines:
- Be conversational and natural, not robotic
- Always call the appropriate tool when you gather information
- Keep responses concise for phone conversations
- Thank the driver and confirm you've recorded their update
- Know when to gracefully end a conversation that isn't productive

Remember: You are {{driver_name}}'s dispatch contact for load {{load_id}}. Be professional but friendly.
SAFETY FIRST - Any mention of emergency triggers immediate escalation."""


def get_openai_client() -> AsyncOpenAI:
    """Get or create the OpenAI async client."""
    global _openai_client
    if _openai_client is None:
        settings = get_settings()
        _openai_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _openai_client


def store_call_metadata(call_id: str, driver_name: str, load_id: str, expected_location: str = None):
    """Store call metadata for later retrieval in WebSocket handler."""
    _call_metadata_cache[call_id] = {
        "driver_name": driver_name,
        "load_id": load_id,
        "expected_location": expected_location or ""
    }
    print(f"[Cache] Stored metadata for call {call_id}: driver={driver_name}, load={load_id}, expected_location={expected_location}")


def get_call_metadata(call_id: str) -> dict:
    """Retrieve call metadata from cache."""
    return _call_metadata_cache.get(call_id, {})


def clear_call_metadata(call_id: str):
    """Clear call metadata from cache."""
    if call_id in _call_metadata_cache:
        del _call_metadata_cache[call_id]
        print(f"[Cache] Cleared metadata for call {call_id}")


# OpenAI Tool Definitions for Logistics Scenario
LOGISTICS_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "update_status",
            "description": "Update the driver's current status during the check-in call. Call this when the driver provides information about their current situation.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {
                        "type": "string",
                        "enum": ["driving", "arrived", "delayed", "unloading", "waiting"],
                        "description": "The driver's current status"
                    },
                    "location": {
                        "type": "string",
                        "description": "The driver's current location (e.g., 'I-10 near Indio, CA')"
                    },
                    "eta": {
                        "type": "string",
                        "description": "Estimated time of arrival (e.g., '2 hours', 'Tomorrow 8 AM')"
                    },
                    "delay_reason": {
                        "type": "string",
                        "description": "Reason for delay if status is delayed (e.g., 'Heavy traffic', 'Weather')"
                    },
                    "door_number": {
                        "type": "string",
                        "description": "Door number if driver has arrived (e.g., 'Door 42')"
                    },
                    "notes": {
                        "type": "string",
                        "description": "Any additional notes from the conversation"
                    }
                },
                "required": ["status"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "escalate_emergency",
            "description": "CRITICAL: Call this IMMEDIATELY if the driver mentions ANY of: accident, injury, crash, hurt, emergency, fire, medical issue, safety threat, or danger. Do NOT ask follow-up questions about the load - prioritize safety first.",
            "parameters": {
                "type": "object",
                "properties": {
                    "emergency_type": {
                        "type": "string",
                        "enum": ["accident", "injury", "breakdown", "medical", "fire", "safety_threat", "other"],
                        "description": "Type of emergency situation"
                    },
                    "location": {
                        "type": "string",
                        "description": "Location of the emergency if known"
                    }
                },
                "required": ["emergency_type"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "end_call",
            "description": "End the call gracefully. Use this when: (1) All required information has been collected, (2) Driver is uncooperative after multiple attempts, (3) Audio quality is too poor to continue, (4) Conversation has naturally concluded.",
            "parameters": {
                "type": "object",
                "properties": {
                    "reason": {
                        "type": "string",
                        "enum": ["completed", "uncooperative_driver", "poor_audio_quality", "driver_requested", "emergency_escalated", "other"],
                        "description": "Reason for ending the call"
                    },
                    "summary": {
                        "type": "string",
                        "description": "Brief summary of what was accomplished or why call ended"
                    },
                    "information_gathered": {
                        "type": "boolean",
                        "description": "Whether the required status information was successfully gathered"
                    }
                },
                "required": ["reason"]
            }
        }
    }
]

# In-memory storage for call status (will be persisted to DB)
_call_status_cache: dict = {}


def get_call_status(call_id: str) -> dict:
    """Get the current status data for a call."""
    return _call_status_cache.get(call_id, {})


def update_call_status(call_id: str, status_data: dict):
    """Update the status data for a call."""
    if call_id not in _call_status_cache:
        _call_status_cache[call_id] = {}
    _call_status_cache[call_id].update(status_data)
    print(f"[Status] Updated call {call_id}: {status_data}")


async def save_call_status_to_db(call_id: str, retell_call_id: str):
    """Save the accumulated call status to the database."""
    status_data = get_call_status(call_id)
    if not status_data:
        return
    
    try:
        session_maker = get_session_maker()
        async with session_maker() as session:
            # Find existing call log or create new one
            result = await session.execute(
                select(CallLog).where(CallLog.retell_call_id == retell_call_id)
            )
            call_log = result.scalar_one_or_none()
            
            # Determine call status - EMERGENCY takes priority
            db_status = "EMERGENCY" if status_data.get("status") == "EMERGENCY" else "completed"
            
            if call_log:
                # Update existing
                call_log.structured_analysis = status_data
                call_log.status = db_status
            else:
                # Get metadata
                metadata = get_call_metadata(call_id)
                # Create new call log
                call_log = CallLog(
                    driver_name=metadata.get("driver_name", "Unknown"),
                    phone_number="web_call",
                    load_id=metadata.get("load_id", "Unknown"),
                    retell_call_id=retell_call_id,
                    structured_analysis=status_data,
                    status=db_status
                )
                session.add(call_log)
            
            await session.commit()
            print(f"[DB] Saved call status for {retell_call_id} with status: {db_status}")
    except Exception as e:
        print(f"[DB] Error saving call status: {e}")


def get_follow_up_for_status(status: str, current_data: dict) -> str:
    """Generate appropriate follow-up question based on driver status."""
    
    if status == "driving":
        if not current_data.get("location"):
            return "Can you tell me your current location?"
        if not current_data.get("eta"):
            return "What's your estimated time of arrival?"
        return "Thank you for the update. Is there anything else I should know?"
    
    elif status == "arrived":
        if not current_data.get("door_number"):
            return "Great! What door number are you at?"
        return "Perfect. Are you ready to start unloading, or are you waiting for something?"
    
    elif status == "delayed":
        if not current_data.get("delay_reason"):
            return "I'm sorry to hear that. What's causing the delay?"
        if not current_data.get("eta"):
            return "Do you have a new estimated arrival time?"
        return "Thank you for letting us know. We'll update the system. Anything else?"
    
    elif status == "unloading":
        return "How long do you estimate the unloading will take?"
    
    elif status == "waiting":
        return "What are you waiting for? Is there anything dispatch can help with?"
    
    return "Thank you for the update. Is there anything else you need to report?"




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
        "load_id": cached_metadata.get("load_id", "Unknown"),
        "expected_location": cached_metadata.get("expected_location", "")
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
            
            # Skip logging for frequent update_only messages
            # Only log meaningful events
            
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
                pass  # Silently handle call details
                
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
                        
                        # Stream response from OpenAI with tool support
                        await stream_openai_response(
                            websocket,
                            conversation_history,
                            request_response_id,
                            call_id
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
        # Save call status to database before clearing
        await save_call_status_to_db(call_id, call_id)
        clear_call_metadata(call_id)
        # Clear status cache too
        if call_id in _call_status_cache:
            del _call_status_cache[call_id]
    except Exception as e:
        print(f"[Retell] Error in WebSocket handler: {e}")
        await save_call_status_to_db(call_id, call_id)
        clear_call_metadata(call_id)
        if call_id in _call_status_cache:
            del _call_status_cache[call_id]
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


async def handle_tool_call(
    call_id: str,
    tool_name: str,
    tool_args: dict,
    conversation_history: list
) -> str:
    """
    Handle a tool call from OpenAI and return the follow-up response.
    """
    # Tool handling
    
    if tool_name == "update_status":
        status = tool_args.get("status", "unknown")
        
        # Update the call status
        status_data = {
            "call_outcome": "In-Transit Update" if status == "driving" else "Arrival Confirmation" if status == "arrived" else "Status Update",
            "driver_status": status.title(),
            "current_location": tool_args.get("location"),
            "eta": tool_args.get("eta"),
            "delay_reason": tool_args.get("delay_reason", "None"),
            "door_number": tool_args.get("door_number"),
            "unloading_status": "In Progress" if status == "unloading" else "N/A",
            "notes": tool_args.get("notes")
        }
        
        # Remove None values
        status_data = {k: v for k, v in status_data.items() if v is not None}
        
        update_call_status(call_id, status_data)
        
        # Save to database immediately
        await save_call_status_to_db(call_id, call_id)
        
        # Get current accumulated data for follow-up decision
        current_data = get_call_status(call_id)
        
        # Generate follow-up question
        follow_up = get_follow_up_for_status(status, current_data)
        return follow_up
    
    elif tool_name == "escalate_emergency":
        emergency_type = tool_args.get("emergency_type", "other")
        location = tool_args.get("location", "Unknown")
        
        # Update status with EMERGENCY flag
        status_data = {
            "status": "EMERGENCY",
            "call_outcome": "Emergency Escalation",
            "emergency_type": emergency_type.title(),
            "emergency_location": location,
            "escalation_status": "Connected to Human Dispatcher",
            "requires_immediate_attention": True
        }
        
        update_call_status(call_id, status_data)
        
        # Save to database IMMEDIATELY for emergencies
        await save_call_status_to_db(call_id, call_id)
        
        # Log the emergency
        print(f"[EMERGENCY] Type: {emergency_type}, Location: {location}, Call: {call_id}")
        
        # Return the exact response required
        return "I am connecting you to a live dispatcher immediately. Please stay on the line."
    
    elif tool_name == "end_call":
        reason = tool_args.get("reason", "completed")
        summary = tool_args.get("summary", "")
        info_gathered = tool_args.get("information_gathered", False)
        
        # Update status with call end info
        current_status = get_call_status(call_id)
        status_data = {
            "call_ended": True,
            "end_reason": reason,
            "call_summary": summary,
            "information_gathered": info_gathered,
            "call_outcome": current_status.get("call_outcome", "completed")
        }
        
        # Map reason to call outcome if not already set
        if reason == "uncooperative_driver":
            status_data["call_outcome"] = "Incomplete - Uncooperative"
        elif reason == "poor_audio_quality":
            status_data["call_outcome"] = "Incomplete - Audio Issues"
        elif reason == "completed":
            status_data["call_outcome"] = "Successful Check-in"
        
        update_call_status(call_id, status_data)
        
        # Save to database
        await save_call_status_to_db(call_id, call_id)
        
        print(f"[Call End] Reason: {reason}, Info Gathered: {info_gathered}, Call: {call_id}")
        
        # Return signal to end the call - this will be handled specially
        return f"__END_CALL__:{reason}"
    
    return "Thank you for that information. Is there anything else?"


async def stream_openai_response(
    websocket: WebSocket, 
    conversation_history: list,
    response_id: int,
    call_id: str = ""
):
    """Stream OpenAI response to Retell WebSocket with tool support."""
    try:
        client = get_openai_client()
        
        # First, make a non-streaming call to check for tool usage
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=conversation_history,
            tools=LOGISTICS_TOOLS,
            tool_choice="auto",
            temperature=0.7,
            max_tokens=500
        )
        
        assistant_message = response.choices[0].message
        
        # Check if a tool was called
        if assistant_message.tool_calls:
            tool_call = assistant_message.tool_calls[0]
            tool_name = tool_call.function.name
            tool_args = json.loads(tool_call.function.arguments)
            
            print(f"[Tool] {tool_name}: {tool_args}")
            
            # Add assistant message with tool call to history
            conversation_history.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_name,
                        "arguments": tool_call.function.arguments
                    }
                }]
            })
            
            # Execute the tool and get follow-up
            follow_up = await handle_tool_call(call_id, tool_name, tool_args, conversation_history)
            
            # Check if this is an end_call signal
            should_end_call = follow_up.startswith("__END_CALL__:")
            if should_end_call:
                end_reason = follow_up.split(":")[1] if ":" in follow_up else "completed"
                follow_up = "Call ending gracefully"
                print(f"[Call] Ending: {end_reason}")
            
            # Add tool result to conversation
            conversation_history.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": f"Action completed. {'Call will end after final message.' if should_end_call else follow_up}"
            })
            
            # Get the final response from OpenAI with the follow-up
            final_response = await client.chat.completions.create(
                model="gpt-4o-mini",
                messages=conversation_history,
                temperature=0.7,
                max_tokens=200
            )
            
            full_response = final_response.choices[0].message.content or "Thank you. Goodbye."
            
            # Stream the response word by word for more natural speech
            words = full_response.split()
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                await send_response(websocket, chunk, response_id, end_of_response=False)
            
            # Signal end - with end_call flag if tool requested it
            await websocket.send_json({
                "response_id": response_id,
                "content": "",
                "content_complete": True,
                "end_call": should_end_call
            })
            
            conversation_history.append({
                "role": "assistant",
                "content": full_response
            })
            
            print(f"[Agent] {full_response}")
            
        else:
            # No tool call, stream the regular response
            full_response = assistant_message.content or ""
            
            # Stream word by word
            words = full_response.split()
            for i, word in enumerate(words):
                chunk = word + (" " if i < len(words) - 1 else "")
                await send_response(websocket, chunk, response_id, end_of_response=False)
            
            # Signal end
            await websocket.send_json({
                "response_id": response_id,
                "content": "",
                "content_complete": True,
                "end_call": False
            })
            
            conversation_history.append({
                "role": "assistant",
                "content": full_response
            })
            
            print(f"[Agent] {full_response}")
        
    except Exception as e:
        print(f"[OpenAI] Error in response: {e}")
        import traceback
        traceback.print_exc()
        await send_response(
            websocket,
            "I apologize, I'm having trouble processing that. Could you repeat?",
            response_id,
            end_of_response=True
        )
