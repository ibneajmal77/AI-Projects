"""Pytest fixtures shared across all test modules.

Test database strategy:
  - CI (DATABASE_URL env var set to a real PostgreSQL): uses that directly.
  - Local / unit tests (no DATABASE_URL): falls back to SQLite in-memory via aiosqlite.
    Models use SA 2.0 Uuid / JSON types that degrade gracefully on SQLite, so most
    unit tests run without a running Postgres instance.
"""

import os
import uuid
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool, StaticPool

from app.db.session import get_db
from app.main import app
from app.models.base import Base
from app.models.tenant import Tenant
from app.models.user import User, UserRole

# ------------------------------------------------------------------
# Database setup — prefer real Postgres in CI, fall back to SQLite
# ------------------------------------------------------------------

_RAW_DB_URL = os.environ.get("DATABASE_URL", "")

if _RAW_DB_URL and "postgresql" in _RAW_DB_URL:
    # CI: use the provided PostgreSQL URL as-is
    TEST_DB_URL = _RAW_DB_URL
    _POOLCLASS = NullPool
    _CONNECT_ARGS: dict = {}
else:
    # Local unit tests: SQLite in-memory
    TEST_DB_URL = "sqlite+aiosqlite:///:memory:"
    _POOLCLASS = StaticPool
    _CONNECT_ARGS = {"check_same_thread": False}

test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args=_CONNECT_ARGS,
    poolclass=_POOLCLASS,
)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()


@pytest_asyncio.fixture
async def test_tenant(db: AsyncSession) -> Tenant:
    tenant = Tenant(
        id=uuid.uuid4(),
        slug=f"test-tenant-{uuid.uuid4().hex[:6]}",
        name="Test Corp",
        industry="insurance",
        is_active=True,
    )
    db.add(tenant)
    await db.flush()
    return tenant


@pytest_asyncio.fixture
async def test_user(db: AsyncSession, test_tenant: Tenant) -> User:
    from app.core.security import hash_password

    user = User(
        id=uuid.uuid4(),
        tenant_id=test_tenant.id,
        email=f"test-{uuid.uuid4().hex[:6]}@example.com",
        hashed_password=hash_password("Password123!"),
        full_name="Test User",
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    await db.flush()
    return user


@pytest_asyncio.fixture
async def auth_headers(test_user: User, test_tenant: Tenant) -> dict:
    from app.core.security import create_access_token

    token = create_access_token(
        str(test_user.id), str(test_tenant.id), test_user.role
    )
    return {"Authorization": f"Bearer {token}"}


@pytest_asyncio.fixture
async def client(db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    app.dependency_overrides[get_db] = lambda: db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
def sample_invoice_pdf() -> bytes:
    """Minimal valid PDF bytes for testing."""
    return (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R"
        b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        b"4 0 obj<</Length 100>>stream\n"
        b"BT /F1 12 Tf 72 720 Td (INVOICE INV-2024-001 Total: $1234.56) Tj ET\n"
        b"endstream\nendobj\n"
        b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"xref\n0 6\n0000000000 65535 f\n"
        b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n450\n%%EOF"
    )


@pytest.fixture
def sample_invoice_data() -> dict:
    return {
        "vendor_name": {"value": "Acme Corp", "confidence": 0.95},
        "invoice_number": {"value": "INV-2024-001", "confidence": 0.99},
        "invoice_date": {"value": "2024-01-15", "confidence": 0.98},
        "total_amount": {"value": "1234.56", "confidence": 0.97},
        "currency": {"value": "USD", "confidence": 0.99},
        "subtotal": {"value": "1100.00", "confidence": 0.90},
        "taxes": [
            {"tax_type": "VAT", "rate_percent": 12.0, "amount": 132.00, "confidence": 0.88}
        ],
        "line_items": [
            {
                "description": "Widget A",
                "quantity": 10,
                "unit_price": 110.00,
                "total": 1100.00,
                "confidence": 0.92,
            }
        ],
    }
