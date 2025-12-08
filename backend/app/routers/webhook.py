"""
Retell Webhook Router - Handles post-call events from Retell AI
"""
from fastapi import APIRouter, Request, BackgroundTasks
from sqlalchemy import select
from app.database import get_session_maker
from app.models import CallLog
from app.analysis import analyze_call, format_transcript_from_retell

router = APIRouter(prefix="/api/webhook", tags=["Webhook"])


async def process_call_ended(call_data: dict):
    """
    Background task to process a completed call.
    Analyzes the transcript and updates the database.
    """
    call_id = call_data.get("call_id", "")
    transcript_data = call_data.get("transcript", [])
    
    # Get call metadata
    metadata = call_data.get("metadata", {})
    driver_name = metadata.get("driver_name", "Unknown")
    load_id = metadata.get("load_id", "Unknown")
    
    # Also check retell_llm_dynamic_variables
    dynamic_vars = call_data.get("retell_llm_dynamic_variables", {})
    if not driver_name or driver_name == "Unknown":
        driver_name = dynamic_vars.get("driver_name", "Unknown")
    if not load_id or load_id == "Unknown":
        load_id = dynamic_vars.get("load_id", "Unknown")
    
    print(f"[Webhook] Processing call_ended for call_id: {call_id}")
    print(f"[Webhook] Driver: {driver_name}, Load: {load_id}")
    
    # Format transcript
    transcript_text = format_transcript_from_retell(transcript_data)
    print(f"[Webhook] Transcript length: {len(transcript_text)} chars")
    
    # Analyze the call
    analysis = await analyze_call(transcript_text, driver_name, load_id)
    print(f"[Webhook] Analysis complete: {analysis.get('call_outcome', 'unknown')}")
    
    # Update or create call log in database
    try:
        session_maker = get_session_maker()
        async with session_maker() as session:
            # Find existing call log by retell_call_id
            result = await session.execute(
                select(CallLog).where(CallLog.retell_call_id == call_id)
            )
            call_log = result.scalar_one_or_none()
            
            if call_log:
                # Update existing record
                call_log.transcript = transcript_text
                call_log.structured_analysis = analysis
                if call_log.status != "EMERGENCY":  # Don't override emergency status
                    call_log.status = "completed"
                print(f"[Webhook] Updated existing call log for {call_id}")
            else:
                # Create new record
                call_log = CallLog(
                    driver_name=driver_name,
                    phone_number=call_data.get("from_number", "web_call"),
                    load_id=load_id,
                    retell_call_id=call_id,
                    transcript=transcript_text,
                    structured_analysis=analysis,
                    status="completed"
                )
                session.add(call_log)
                print(f"[Webhook] Created new call log for {call_id}")
            
            await session.commit()
            print(f"[Webhook] Successfully saved call log to database")
            
    except Exception as e:
        print(f"[Webhook] Error saving to database: {e}")


@router.post("/retell-webhook")
async def retell_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Handle webhook events from Retell AI.
    
    Retell sends various events including:
    - call_started: When a call begins
    - call_ended: When a call ends (contains transcript)
    - call_analyzed: When Retell's analysis is complete
    """
    try:
        payload = await request.json()
        
        event_type = payload.get("event", "")
        call_data = payload.get("call", {})
        
        print(f"[Webhook] Received event: {event_type}")
        
        if event_type == "call_ended":
            # Process in background to respond quickly
            background_tasks.add_task(process_call_ended, call_data)
            return {"status": "processing", "message": "Call analysis queued"}
        
        elif event_type == "call_started":
            call_id = call_data.get("call_id", "")
            print(f"[Webhook] Call started: {call_id}")
            return {"status": "acknowledged", "event": "call_started"}
        
        elif event_type == "call_analyzed":
            # Retell's own analysis - we can merge this with ours if needed
            call_id = call_data.get("call_id", "")
            print(f"[Webhook] Retell analysis received for: {call_id}")
            return {"status": "acknowledged", "event": "call_analyzed"}
        
        else:
            print(f"[Webhook] Unknown event type: {event_type}")
            return {"status": "ignored", "event": event_type}
            
    except Exception as e:
        print(f"[Webhook] Error processing webhook: {e}")
        return {"status": "error", "message": str(e)}


@router.get("/retell-webhook")
async def retell_webhook_verify():
    """
    Verification endpoint for Retell webhook setup.
    """
    return {"status": "ok", "message": "Retell webhook endpoint is active"}
