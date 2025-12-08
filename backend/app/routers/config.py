from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc
from typing import List

from app.database import get_db
from app.models import AgentConfig
from app.schemas import AgentConfigCreate, AgentConfigResponse

router = APIRouter(prefix="/api/config", tags=["Agent Configuration"])


@router.post("/", response_model=AgentConfigResponse)
async def create_agent_config(
    config: AgentConfigCreate,
    db: AsyncSession = Depends(get_db)
):
    """Create a new agent configuration."""
    db_config = AgentConfig(
        agent_name=config.agent_name,
        system_prompt=config.system_prompt,
        voice_id=config.voice_id
    )
    db.add(db_config)
    await db.commit()
    await db.refresh(db_config)
    return db_config


@router.get("/", response_model=List[AgentConfigResponse])
async def get_all_configs(
    db: AsyncSession = Depends(get_db)
):
    """Get all agent configurations."""
    result = await db.execute(
        select(AgentConfig).order_by(desc(AgentConfig.created_at))
    )
    configs = result.scalars().all()
    return configs


@router.get("/latest", response_model=AgentConfigResponse)
async def get_latest_config(
    db: AsyncSession = Depends(get_db)
):
    """Get the most recent agent configuration."""
    result = await db.execute(
        select(AgentConfig).order_by(desc(AgentConfig.created_at)).limit(1)
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="No agent configuration found")
    
    return config


@router.get("/{config_id}", response_model=AgentConfigResponse)
async def get_config_by_id(
    config_id: str,
    db: AsyncSession = Depends(get_db)
):
    """Get a specific agent configuration by ID."""
    result = await db.execute(
        select(AgentConfig).where(AgentConfig.id == config_id)
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Agent configuration not found")
    
    return config
