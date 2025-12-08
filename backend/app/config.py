from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    supabase_db_url: str
    
    # Retell AI
    retell_api_key: str = ""
    retell_agent_id: str = ""  # Default Retell Agent ID
    
    # OpenAI
    openai_api_key: str
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
