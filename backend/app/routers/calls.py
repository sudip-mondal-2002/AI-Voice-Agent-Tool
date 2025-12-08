from typing import Optional, List, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select, desc
from retell import Retell
from app.config import get_settings
from app.database import get_session_maker
from app.models import CallLog
from app.retell_handler import store_call_metadata

router = APIRouter(prefix="/api/calls", tags=["Calls"])


class RegisterCallRequest(BaseModel):
    """Request body for registering a web call."""
    agent_id: Optional[str] = None  # Optional - will use env default if not provided
    driver_name: str
    load_id: str
    expected_location: Optional[str] = None  # Expected GPS/system location for comparison


class RegisterCallResponse(BaseModel):
    """Response for register call endpoint."""
    access_token: str
    call_id: str


class FrontendConfigResponse(BaseModel):
    """Frontend configuration from backend."""
    agent_id: str
    voice_options: List[dict]


@router.get("/config", response_model=FrontendConfigResponse)
async def get_frontend_config():
    """Get configuration needed by frontend."""
    settings = get_settings()
    
    # ElevenLabs voice options
    voice_options = [
        {"id": "11labs-Adrian", "name": "Adrian (American Male)"},
        {"id": "11labs-Myra", "name": "Myra (American Female)"},
        {"id": "11labs-Chris", "name": "Chris (American Male)"},
        {"id": "11labs-Marissa", "name": "Marissa (American Female)"},
        {"id": "11labs-Nathan", "name": "Nathan (American Male)"},
        {"id": "11labs-Sarah", "name": "Sarah (American Female)"},
        {"id": "11labs-Paula", "name": "Paula (American Female)"},
        {"id": "11labs-Ryan", "name": "Ryan (American Male)"},
        {"id": "11labs-Elena", "name": "Elena (American Female)"},
        {"id": "11labs-Anthony", "name": "Anthony (American Male)"},
    ]
    
    return FrontendConfigResponse(
        agent_id=settings.retell_agent_id or "",
        voice_options=voice_options
    )


@router.post("/register-call", response_model=RegisterCallResponse)
async def register_web_call(request: RegisterCallRequest):
    """
    Register a web call with Retell AI.
    
    This endpoint creates a new web call and returns the access token
    needed to initialize the Retell Web Client.
    """
    settings = get_settings()
    
    if not settings.retell_api_key:
        raise HTTPException(
            status_code=500, 
            detail="Retell API key not configured"
        )
    
    # Use provided agent_id or fall back to env default
    agent_id = request.agent_id or settings.retell_agent_id
    if not agent_id:
        raise HTTPException(
            status_code=400,
            detail="Agent ID not provided and no default configured"
        )
    
    try:
        retell_client = Retell(api_key=settings.retell_api_key)
        
        # Build dynamic variables
        dynamic_vars = {
            "driver_name": request.driver_name,
            "load_id": request.load_id,
        }
        if request.expected_location:
            dynamic_vars["expected_location"] = request.expected_location
        
        # Create web call with dynamic variables for the agent
        web_call_response = retell_client.call.create_web_call(
            agent_id=agent_id,
            retell_llm_dynamic_variables=dynamic_vars,
            metadata={
                "driver_name": request.driver_name,
                "load_id": request.load_id,
                "expected_location": request.expected_location or "",
            }
        )
        
        print(f"[Retell] Registered web call: {web_call_response.call_id}")
        print(f"[Retell] Driver: {request.driver_name}, Load: {request.load_id}, Expected Location: {request.expected_location}")
        
        # Store metadata for the WebSocket handler to use (with expected_location)
        store_call_metadata(
            web_call_response.call_id,
            request.driver_name,
            request.load_id,
            request.expected_location
        )
        
        return RegisterCallResponse(
            access_token=web_call_response.access_token,
            call_id=web_call_response.call_id
        )
        
    except Exception as e:
        print(f"[Retell] Error registering call: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to register call: {str(e)}"
        )


# Response models for call history
class CallLogResponse(BaseModel):
    """Response model for a single call log."""
    id: str
    driver_name: str
    phone_number: str
    load_id: str
    transcript: Optional[str] = None
    structured_analysis: Optional[Any] = None
    status: str
    retell_call_id: Optional[str] = None
    created_at: str
    updated_at: str
    
    class Config:
        from_attributes = True


@router.get("/history", response_model=List[CallLogResponse])
async def get_call_history(limit: int = 50, status: Optional[str] = None):
    """
    Get call history from the database.
    
    Args:
        limit: Maximum number of records to return (default 50)
        status: Filter by status (optional)
    """
    try:
        session_maker = get_session_maker()
        async with session_maker() as session:
            query = select(CallLog).order_by(desc(CallLog.created_at)).limit(limit)
            
            if status:
                query = query.where(CallLog.status == status)
            
            result = await session.execute(query)
            call_logs = result.scalars().all()
            
            return [
                CallLogResponse(
                    id=str(log.id),
                    driver_name=log.driver_name,
                    phone_number=log.phone_number,
                    load_id=log.load_id,
                    transcript=log.transcript,
                    structured_analysis=log.structured_analysis,
                    status=log.status,
                    retell_call_id=log.retell_call_id,
                    created_at=log.created_at.isoformat() if log.created_at else "",
                    updated_at=log.updated_at.isoformat() if log.updated_at else ""
                )
                for log in call_logs
            ]
            
    except Exception as e:
        print(f"[Calls] Error fetching history: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch call history: {str(e)}"
        )


@router.get("/history/{call_id}", response_model=CallLogResponse)
async def get_call_detail(call_id: str):
    """
    Get details for a specific call.
    
    Args:
        call_id: The call ID (UUID or retell_call_id)
    """
    try:
        session_maker = get_session_maker()
        async with session_maker() as session:
            # Try to find by UUID first, then by retell_call_id
            result = await session.execute(
                select(CallLog).where(
                    (CallLog.id == call_id) | (CallLog.retell_call_id == call_id)
                )
            )
            call_log = result.scalar_one_or_none()
            
            if not call_log:
                raise HTTPException(status_code=404, detail="Call not found")
            
            return CallLogResponse(
                id=str(call_log.id),
                driver_name=call_log.driver_name,
                phone_number=call_log.phone_number,
                load_id=call_log.load_id,
                transcript=call_log.transcript,
                structured_analysis=call_log.structured_analysis,
                status=call_log.status,
                retell_call_id=call_log.retell_call_id,
                created_at=call_log.created_at.isoformat() if call_log.created_at else "",
                updated_at=call_log.updated_at.isoformat() if call_log.updated_at else ""
            )
            
    except HTTPException:
        raise
    except Exception as e:
        print(f"[Calls] Error fetching call detail: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch call detail: {str(e)}"
        )
