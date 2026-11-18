from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config.settings import settings

# SQLite (CI/dev fallback) rejects pool_size/max_overflow; only queue-pool supports them
_is_sqlite = str(settings.DATABASE_URL).startswith("sqlite")
_engine_kwargs = (
    {}
    if _is_sqlite
    else {
        "pool_size": 50,
        "pool_recycle": 600,
        "max_overflow": 10,
        "pool_timeout": 60,
    }
)

engine = create_async_engine(
    str(settings.DATABASE_URL),
    echo=False,
    **_engine_kwargs,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


DBBase = declarative_base()
