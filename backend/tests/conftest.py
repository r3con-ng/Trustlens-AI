import pytest
from httpx import ASGITransport, AsyncClient

from backend.app.main import app


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
async def client():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://testserver") as session:
        yield session


@pytest.fixture
async def running_client():
    async with app.router.lifespan_context(app) as state:
        async def app_with_state(scope, receive, send):
            await app({**scope, "state": state.copy()}, receive, send)

        async with AsyncClient(transport=ASGITransport(app=app_with_state), base_url="http://testserver") as session:
            yield session, state
