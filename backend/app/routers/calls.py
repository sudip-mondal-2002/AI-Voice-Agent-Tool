from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from retell import Retell
from app.config import get_settings
from app.retell_handler import store_call_metadata

router = APIRouter(prefix="/api/calls", tags=["Calls"])


class RegisterCallRequest(BaseModel):
    """Request body for registering a web call."""
    agent_id: str
    driver_name: str
    load_id: str


class RegisterCallResponse(BaseModel):
    """Response for register call endpoint."""
    access_token: str
    call_id: str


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
    
    try:
        retell_client = Retell(api_key=settings.retell_api_key)
        
        # Create web call with dynamic variables for the agent
        web_call_response = retell_client.call.create_web_call(
            agent_id=request.agent_id,
            retell_llm_dynamic_variables={
                "driver_name": request.driver_name,
                "load_id": request.load_id,
            },
            metadata={
                "driver_name": request.driver_name,
                "load_id": request.load_id,
            }
        )
        
        print(f"[Retell] Registered web call: {web_call_response.call_id}")
        print(f"[Retell] Driver: {request.driver_name}, Load: {request.load_id}")
        
        # Store metadata for the WebSocket handler to use
        store_call_metadata(
            web_call_response.call_id,
            request.driver_name,
            request.load_id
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
