"""
Call Analysis Module - Post-processing transcripts with GPT-4o-mini
"""
import json
from openai import AsyncOpenAI
from app.config import get_settings

# Lazy initialization for OpenAI client
_analysis_client = None


def get_analysis_client() -> AsyncOpenAI:
    """Get or create the OpenAI async client for analysis."""
    global _analysis_client
    if _analysis_client is None:
        settings = get_settings()
        _analysis_client = AsyncOpenAI(api_key=settings.openai_api_key)
    return _analysis_client


# JSON schema for structured analysis
ANALYSIS_SCHEMA = {
    "type": "object",
    "properties": {
        "call_outcome": {
            "type": "string",
            "enum": ["successful_checkin", "status_update", "arrival_confirmation", "delay_reported", "emergency_escalation", "incomplete", "no_answer"],
            "description": "The overall outcome of the call"
        },
        "driver_status": {
            "type": "string",
            "enum": ["driving", "arrived", "delayed", "unloading", "waiting", "emergency", "unknown"],
            "description": "The driver's current status"
        },
        "current_location": {
            "type": "string",
            "description": "Driver's reported location, if mentioned"
        },
        "eta": {
            "type": "string",
            "description": "Estimated time of arrival, if mentioned"
        },
        "delay_reason": {
            "type": "string",
            "description": "Reason for delay, if applicable"
        },
        "door_number": {
            "type": "string",
            "description": "Door number at destination, if mentioned"
        },
        "emergency_details": {
            "type": "object",
            "properties": {
                "is_emergency": {"type": "boolean"},
                "emergency_type": {"type": "string"},
                "location": {"type": "string"},
                "injuries_reported": {"type": "boolean"},
                "requires_immediate_action": {"type": "boolean"}
            },
            "description": "Emergency information if any emergency was reported"
        },
        "driver_sentiment": {
            "type": "string",
            "enum": ["cooperative", "neutral", "frustrated", "uncooperative", "distressed"],
            "description": "The driver's overall sentiment during the call"
        },
        "action_items": {
            "type": "array",
            "items": {"type": "string"},
            "description": "List of follow-up actions needed"
        },
        "summary": {
            "type": "string",
            "description": "Brief summary of the call in 1-2 sentences"
        },
        "key_information": {
            "type": "object",
            "properties": {
                "load_id_confirmed": {"type": "boolean"},
                "driver_name_confirmed": {"type": "boolean"},
                "delivery_on_track": {"type": "boolean"}
            }
        }
    },
    "required": ["call_outcome", "driver_status", "summary"]
}


async def analyze_call(transcript: str, driver_name: str = "", load_id: str = "") -> dict:
    """
    Analyze a call transcript using GPT-4o-mini.
    
    Args:
        transcript: The full call transcript text
        driver_name: The driver's name (for context)
        load_id: The load ID (for context)
    
    Returns:
        dict: Structured analysis of the call
    """
    if not transcript or not transcript.strip():
        return {
            "call_outcome": "incomplete",
            "driver_status": "unknown",
            "summary": "No transcript available for analysis",
            "error": "Empty transcript"
        }
    
    try:
        client = get_analysis_client()
        
        system_prompt = """You are an expert logistics call analyst. Analyze the following call transcript between a dispatch agent and a truck driver.

Extract structured information from the conversation. Be accurate and only include information that was explicitly mentioned in the transcript.

Context:
- Driver Name: {driver_name}
- Load ID: {load_id}

Analyze the transcript and return a JSON object with the analysis.""".format(
            driver_name=driver_name or "Unknown",
            load_id=load_id or "Unknown"
        )
        
        response = await client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Analyze this call transcript:\n\n{transcript}"}
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
            max_tokens=1000
        )
        
        analysis_text = response.choices[0].message.content
        analysis = json.loads(analysis_text)
        
        print(f"[Analysis] Successfully analyzed transcript ({len(transcript)} chars)")
        return analysis
        
    except json.JSONDecodeError as e:
        print(f"[Analysis] JSON parsing error: {e}")
        return {
            "call_outcome": "incomplete",
            "driver_status": "unknown", 
            "summary": "Analysis failed - invalid JSON response",
            "error": str(e)
        }
    except Exception as e:
        print(f"[Analysis] Error analyzing call: {e}")
        return {
            "call_outcome": "incomplete",
            "driver_status": "unknown",
            "summary": f"Analysis failed: {str(e)}",
            "error": str(e)
        }


def format_transcript_from_retell(transcript_data: list) -> str:
    """
    Format Retell transcript data into readable text.
    
    Args:
        transcript_data: List of transcript entries from Retell webhook
    
    Returns:
        str: Formatted transcript text
    """
    if not transcript_data:
        return ""
    
    lines = []
    for entry in transcript_data:
        role = entry.get("role", "unknown").title()
        content = entry.get("content", "")
        if content:
            lines.append(f"{role}: {content}")
    
    return "\n".join(lines)
