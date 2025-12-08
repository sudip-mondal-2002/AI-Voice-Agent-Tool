from pydantic import BaseModel
from typing import Optional
from datetime import datetime
import uuid


class AgentConfigCreate(BaseModel):
    """Schema for creating a new agent config."""
    agent_name: str = "Default Agent"
    system_prompt: str
    voice_id: str


class AgentConfigResponse(BaseModel):
    """Schema for agent config response."""
    id: uuid.UUID
    agent_name: str
    system_prompt: str
    voice_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class AgentConfigUpdate(BaseModel):
    """Schema for updating an agent config."""
    agent_name: Optional[str] = None
    system_prompt: Optional[str] = None
    voice_id: Optional[str] = None
