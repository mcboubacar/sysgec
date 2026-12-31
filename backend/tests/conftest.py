import pytest_asyncio
from app.db import get_session
from app.document_services import get_storage
from app.keycloak_sessions import KeycloakCandidateCheck
from app.main import _keycloak_candidate_lookup, app
from app.models import Base, OrganizationalUnit, RoleCode, User
from app.schemas import UserContext
from app.security import current_user
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


class InMemoryStorage:
    def __init__(self):
        self.objects = {}

    def put(self, key, content, mime_type):
        self.objects[key] = (content, mime_type)

    def get(self, key):
        return self.objects[key][0]

    def presigned_get_url(self, key, expires_in):
        return f"memory://{key}?expires={expires_in}"


@pytest_asyncio.fixture
async def client():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with factory() as session:
        unit = OrganizationalUnit(name="Bureau courrier", code="BC", level=1)
        session.add(unit)
        await session.flush()
        session.add(
            User(
                oidc_subject="subject-1",
                email="admin@example.test",
                display_name="Admin",
                organizational_unit_id=unit.id,
                job_function="Administrateur fonctionnel",
            )
        )
        await session.commit()

    async def override_session():
        async with factory() as session:
            yield session

    async def override_user():
        return UserContext(
            subject="subject-1",
            email="admin@example.test",
            roles=["FUNCTIONAL_ADMIN", "MAIL_OFFICE"],
        )

    storage = InMemoryStorage()

    def override_storage():
        return storage

    async def override_candidate_lookup():
        async def lookup(_subject: str):
            return KeycloakCandidateCheck(
                True, frozenset(role.value for role in RoleCode)
            )

        return lookup

    app.dependency_overrides[get_session] = override_session
    app.dependency_overrides[current_user] = override_user
    app.dependency_overrides[get_storage] = override_storage
    app.dependency_overrides[_keycloak_candidate_lookup] = override_candidate_lookup
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    await engine.dispose()
