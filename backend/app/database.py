from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.config import get_settings
from app.models import Base

# Lazy initialization - engine created on first use
_engine = None
_async_session_maker = None


def _get_database_url() -> str:
    """Get and format database URL for asyncpg."""
    settings = get_settings()
    url = settings.supabase_db_url
    
    # Convert postgres:// to postgresql+asyncpg:// for async support
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    
    # Remove pgbouncer parameter if present (not supported by asyncpg)
    if "pgbouncer=true" in url:
        url = url.replace("?pgbouncer=true", "").replace("&pgbouncer=true", "")
    
    return url


def get_engine():
    """Get or create the SQLAlchemy async engine."""
    global _engine
    if _engine is None:
        _engine = create_async_engine(
            _get_database_url(), 
            echo=True,
            # Required for Supabase pgbouncer - disable prepared statement caching
            connect_args={
                "statement_cache_size": 0,
                "prepared_statement_cache_size": 0,
            }
        )
    return _engine


def get_session_maker():
    """Get or create the async session maker."""
    global _async_session_maker
    if _async_session_maker is None:
        _async_session_maker = async_sessionmaker(
            get_engine(), 
            class_=AsyncSession, 
            expire_on_commit=False
        )
    return _async_session_maker


async def init_db():
    """Create all tables in the database."""
    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncSession:
    """Dependency to get database session."""
    session_maker = get_session_maker()
    async with session_maker() as session:
        try:
            yield session
        finally:
            await session.close()
