from sqlalchemy import LargeBinary, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

# Build the async database URL
DATABASE_URL = settings.database_url

if DATABASE_URL.startswith("sqlite:///"):
    # Local SQLite
    DATABASE_URL = DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")
elif DATABASE_URL.startswith("postgresql://"):
    # Render PostgreSQL — use async driver
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+asyncpg://", 1)
elif DATABASE_URL.startswith("postgres://"):
    # Some providers use legacy "postgres://" scheme
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+asyncpg://", 1)

engine = create_async_engine(
    DATABASE_URL,
    echo=settings.debug,
    connect_args={"check_same_thread": False} if "sqlite" in DATABASE_URL else {},
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_add_workspace_storage_columns)


def _add_workspace_storage_columns(connection):
    binary_type = connection.dialect.type_compiler.process(LargeBinary())
    additions = {
        "resumes": {
            "owner_id": "VARCHAR(64)",
            "file_content": binary_type,
        },
        "optimization_sessions": {
            "error_message": "TEXT",
            "output_docx_content": binary_type,
        },
    }
    inspector = inspect(connection)
    for table, new_columns in additions.items():
        existing = {column["name"] for column in inspector.get_columns(table)}
        for column, column_type in new_columns.items():
            if column not in existing:
                connection.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}")
                )
    connection.execute(text(
        "CREATE INDEX IF NOT EXISTS ix_resumes_owner_id ON resumes (owner_id)"
    ))
