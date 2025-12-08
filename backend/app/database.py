from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from supabase import create_client, Client
from app.config import get_settings
from app.models import Base


settings = get_settings()

# SQLAlchemy async engine for direct database access
DATABASE_URL = settings.supabase_db_url

engine = create_async_engine(DATABASE_URL, echo=True)
async_session_maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def init_db():
    """Create all tables in the database."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    """Dependency to get database session."""
    async with async_session_maker() as session:
        try:
            yield session
        finally:
            await session.close()


# Supabase client for additional features (auth, storage, etc.)
def get_supabase_client() -> Client:
    """Get Supabase client for non-SQL operations."""
    return create_client(settings.supabase_url, settings.supabase_key)
