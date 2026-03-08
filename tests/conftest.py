"""
Test configuration and fixtures.

This module provides shared fixtures for all tests.
"""
import pytest
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import Base, get_db
from app.core.security import get_password_hash
from app.models.user import User, UserRole
from app.models.parking import Parking, ParkingStatus

# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def db_session():
    """Create test database session."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    
    # Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Create session
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session
    
    # Drop tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    
    await engine.dispose()


@pytest.fixture
async def client(db_session):
    """Create test client."""
    async def override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()


@pytest.fixture
async def test_user(db_session):
    """Create test user."""
    user = User(
        email="testuser@example.com",
        hashed_password=get_password_hash("Test123!"),
        full_name="Test User",
        role=UserRole.USER,
        is_active=True
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    return {"email": user.email, "password": "Test123!", "id": user.id, "full_name": user.full_name}


@pytest.fixture
async def test_admin(db_session):
    """Create test admin user."""
    admin = User(
        email="admin@example.com",
        hashed_password=get_password_hash("Admin123!"),
        full_name="Admin User",
        role=UserRole.ADMIN,
        is_active=True
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return {"email": admin.email, "password": "Admin123!", "id": admin.id}


@pytest.fixture
async def auth_headers(client, test_user):
    """Get authentication headers for test user."""
    response = await client.post("/api/v1/auth/login", data={
        "username": test_user["email"],
        "password": test_user["password"]
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def admin_headers(client, test_admin):
    """Get authentication headers for admin user."""
    response = await client.post("/api/v1/auth/login", data={
        "username": test_admin["email"],
        "password": test_admin["password"]
    })
    token = response.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def test_parking(db_session, test_user):
    """Create test parking."""
    parking = Parking(
        latitude=48.8566,
        longitude=2.3522,
        address="Test Address",
        city="Paris",
        postal_code="75001",
        status=ParkingStatus.AVAILABLE,
        description="Test parking spot",
        created_by_user_id=test_user["id"]
    )
    db_session.add(parking)
    await db_session.commit()
    await db_session.refresh(parking)
    return parking
