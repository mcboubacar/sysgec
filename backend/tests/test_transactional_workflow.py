import asyncio
import os
import secrets
import string
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
from app import main
from app.config import Settings, get_settings
from app.db import get_session
from app.document_services import get_storage
from app.models import (
    Assignment,
    AuditLog,
    Correspondence,
    CorrespondenceType,
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    IncomingStatus,
    NumberingSequence,
    OcrStatus,
    OrganizationalUnit,
    OutgoingDetails,
    User,
    WorkflowEvent,
)
from app.schemas import UserContext
from app.security import current_user
from fastapi import Request
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from conftest import InMemoryStorage
from signed_sample import add_signed_version


@pytest.mark.asyncio
async def test_postgres_search_filters_and_document_excerpt(postgres_client):
    api, factory, _, _ = postgres_client
    created = await api.post(
        "/api/v1/incoming",
        json={
            "subject": "Plan solaire",
            "received_at": "2026-12-21T10:00:00Z",
            "external_reference": "EXT-SOLAIRE",
            "sender": {"name": "Service Atlas"},
        },
    )
    assert created.status_code == 201
    identifier = created.json()["id"]
    uploaded = await api.post(
        f"/api/v1/correspondences/{identifier}/documents",
        files={
            "file": ("scan.pdf", b"%PDF-1.4\n", "application/pdf"),
        },
    )
    assert uploaded.status_code == 201
    async with factory.begin() as session:
        document = await session.get(Document, UUID(uploaded.json()["id"]))
        document.security_status = DocumentSecurityStatus.CLEAN
        document.ocr_status = OcrStatus.COMPLETED
        document.normalized_text = "Introduction " * 40 + "mention documentaire solaire"
    for mode, q, expected in [
        ("documents", "documentaire", True),
        ("documents", "documenta", True),
        ("documents", "mention documenta", True),
        ("documents", "mentaire", False),
        ("metadata", "documentaire", False),
        ("all", "documentaire", True),
    ]:
        response = await api.get(
            "/api/v1/search", params={"q": q, "mode": mode, "sort": "relevance"}
        )
        assert response.status_code == 200
        assert bool(response.json()) is expected
        if expected:
            assert response.json()[0]["correspondence_id"] == identifier
            assert response.json()[0]["snippet_source"] == "document"
            assert "documentaire" in response.json()[0]["snippet"]
    filtered = await api.get(
        "/api/v1/search",
        params={
            "external_reference": "EXT-SOLAIRE",
            "sender": "Atlas",
            "received_date": "2026-12-21",
        },
    )
    assert filtered.status_code == 200
    assert [item["correspondence_id"] for item in filtered.json()] == [identifier]
    tags = await api.put(
        f"/api/v1/correspondences/{identifier}/keywords",
        json={"expected_row_version": created.json()["row_version"], "keywords": ["Planification"]},
    )
    assert tags.status_code == 200
    tagged = await api.get("/api/v1/search", params={"keyword": "planification"})
    assert tagged.status_code == 200
    assert [item["correspondence_id"] for item in tagged.json()] == [identifier]


DRAFT = {
    "subject": "Courrier témoin",
    "draft_text": "Original",
    "recipients": [{"name": "Service"}],
}


def session_for_test():
    return asynccontextmanager(main.app.dependency_overrides[get_session])()


async def make_draft(client):
    response = await client.post("/api/v1/outgoing", json=DRAFT)
    assert response.status_code == 201
    return response.json()["id"]


async def make_signed(client):
    identifier = await make_draft(client)
    async with session_for_test() as session:
        item = await session.get(Correspondence, UUID(identifier))
        await add_signed_version(session, item)
        await session.commit()
    return identifier


@pytest.mark.asyncio
async def test_stale_draft_cannot_overwrite_or_submit_unseen_revision(client):
    identifier = await make_draft(client)
    path = f"/api/v1/outgoing/{identifier}"
    for payload in [
        {"content_text": "Sans version"},
        {"content_text": "Zéro", "expected_row_version": 0},
    ]:
        assert (await client.post(f"{path}/versions", json=payload)).status_code == 422
    payload = {"expected_row_version": 1, "content_text": "Révision retenue"}
    saved = await client.post(f"{path}/versions", json=payload)
    assert saved.status_code == 201
    assert saved.json()["row_version"] == saved.json()["current_version_number"] == 2
    assert saved.json()["content_text"] == payload["content_text"]
    for command, body in [
        ("versions", payload | {"content_text": "Écriture tardive"}),
        ("submit", {"expected_row_version": 1}),
    ]:
        assert (await client.post(f"{path}/{command}", json=body)).status_code == 409
    async with session_for_test() as session:
        item = await session.get(Correspondence, UUID(identifier))
        assert (item.row_version, item.status) == (2, IncomingStatus.DRAFT)
        versions = await session.scalars(
            select(DocumentVersion.content_text).order_by(DocumentVersion.version_number)
        )
        assert versions.all() == ["Original", "Révision retenue"]
        event = (
            await session.scalars(
                select(WorkflowEvent).where(WorkflowEvent.action == "OUTGOING_VERSION_CREATED")
            )
        ).one()
        assert event.previous_status == event.new_status == "DRAFT"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.action == event.action, AuditLog.resource_id == identifier)
            )
            == 1
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("operation", ["versions", "register"])
async def test_audit_failure_rolls_back_the_entire_command(client, monkeypatch, operation):
    identifier = await (make_signed(client) if operation == "register" else make_draft(client))
    path = f"/api/v1/outgoing/{identifier}/{operation}"
    payload = {"expected_row_version": 1}
    if operation == "versions":
        payload["content_text"] = "Révision"

    async def interrupted(session, *args):
        await session.flush()
        raise RuntimeError("Interruption simulée")

    with monkeypatch.context() as patch:
        patch.setattr(main, "audit", interrupted)
        with pytest.raises(RuntimeError, match="Interruption simulée"):
            await client.post(path, json=payload)
    async with session_for_test() as session:
        item = await session.get(Correspondence, UUID(identifier))
        assert item.row_version == 1 and item.reference.startswith("DEP-PROJET-")
        assert item.status == (
            IncomingStatus.SIGNED if operation == "register" else IncomingStatus.DRAFT
        )
        assert (await session.get(OutgoingDetails, item.id)).official_number is None
        assert await session.scalar(select(NumberingSequence)) is None
        assert await session.scalar(select(func.count()).select_from(WorkflowEvent)) == 1
        assert await session.scalar(select(func.count()).select_from(DocumentVersion)) == (
            2 if operation == "register" else 1
        )
    retry = await client.post(path, json=payload)
    assert retry.status_code == (200 if operation == "register" else 201)
    if operation == "register":
        assert retry.json()["official_number"].endswith("-000001")
        assert retry.json()["reference"] == retry.json()["official_number"]
        assert (await client.post(path, json=payload)).status_code == 409


@pytest.mark.parametrize("prefix", ["", "A", "12", "ARR", "départ", "ABCDEFGHI"])
def test_invalid_or_duplicate_number_prefixes_are_rejected(prefix):
    with pytest.raises(ValidationError):
        Settings(incoming_number_prefix="ARR", outgoing_number_prefix=prefix)


@pytest.mark.asyncio
async def test_numbering_recovers_imports_and_separates_years_and_prefixes(client, monkeypatch):
    year = datetime.now(UTC).year
    monkeypatch.setattr(get_settings(), "incoming_number_prefix", "ENT")
    monkeypatch.setattr(get_settings(), "outgoing_number_prefix", "SOR")
    async with session_for_test() as session:
        session.add_all(
            [
                NumberingSequence(prefix="SOR", year=year, last_value=4),
                NumberingSequence(prefix="ENT", year=year - 1, last_value=70),
            ]
        )
        for reference in (
            f"SOR-{year}-000005",
            f"SOR-{year}-000014",
            f"ENT-{year}-123456789012",
            f"ENT-{year}-1000000",
            f"ENT-{year}-AABBCCDDEEFF",
        ):
            session.add(
                Correspondence(
                    type=CorrespondenceType.INCOMING, reference=reference, subject="Import"
                )
            )
        await session.commit()
    incoming = await client.post(
        "/api/v1/incoming",
        json={"subject": "Test", "sender": {"name": "Test"}, "received_at": "2026-12-21T10:00:00Z"},
    )
    assert incoming.status_code == 201
    assert incoming.json()["reference"] == f"ENT-{year}-1000001"
    identifier = await make_signed(client)
    registered = await client.post(
        f"/api/v1/outgoing/{identifier}/register", json={"expected_row_version": 1}
    )
    assert registered.status_code == 200
    assert registered.json()["official_number"] == f"SOR-{year}-000015"


@pytest.mark.asyncio
async def test_already_numbered_import_never_gets_a_second_number(client):
    identifier = await make_signed(client)
    original = f"DEP-{datetime.now(UTC).year}-000047"
    async with session_for_test() as session:
        details = await session.get(OutgoingDetails, UUID(identifier))
        details.official_number = original
        await session.commit()
    response = await client.post(
        f"/api/v1/outgoing/{identifier}/register", json={"expected_row_version": 1}
    )
    assert response.status_code == 409
    async with session_for_test() as session:
        assert (await session.get(OutgoingDetails, UUID(identifier))).official_number == original
        assert await session.scalar(select(NumberingSequence)) is None

    next_id = await make_signed(client)
    result = await client.post(
        f"/api/v1/outgoing/{next_id}/register", json={"expected_row_version": 1}
    )
    assert result.status_code == 200
    assert result.json()["official_number"] == f"DEP-{datetime.now(UTC).year}-000048"


@pytest.mark.asyncio
async def test_exhausted_counter_never_wraps(client):
    identifier = await make_signed(client)
    async with session_for_test() as session:
        session.add(
            NumberingSequence(prefix="DEP", year=datetime.now(UTC).year, last_value=2_147_483_647)
        )
        await session.commit()
    response = await client.post(
        f"/api/v1/outgoing/{identifier}/register", json={"expected_row_version": 1}
    )
    assert response.status_code == 409
    async with session_for_test() as session:
        assert (await session.get(OutgoingDetails, UUID(identifier))).official_number is None
        assert await session.scalar(select(NumberingSequence.last_value)) == 2_147_483_647


@pytest_asyncio.fixture
async def postgres_client(monkeypatch):
    """Use a disposable, migrated PostgreSQL database, never the application DATABASE_URL."""
    url = os.getenv("SYSGEC_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Base de test PostgreSQL dédiée non configurée")
    engine = create_async_engine(url)
    assert engine.dialect.name == "postgresql"
    factory = async_sessionmaker(engine, expire_on_commit=False)
    tag = "".join(secrets.choice(string.ascii_uppercase) for _ in range(6))
    monkeypatch.setattr(get_settings(), "incoming_number_prefix", "I" + tag)
    monkeypatch.setattr(get_settings(), "outgoing_number_prefix", "O" + tag)
    subjects = [str(uuid4()), str(uuid4())]
    async with factory.begin() as session:
        unit = OrganizationalUnit(name="Test", code=tag)
        session.add(unit)
        await session.flush()
        for subject in subjects:
            session.add(
                User(
                    oidc_subject=subject,
                    email=f"{subject}@example.test",
                    display_name="Agent",
                    organizational_unit_id=unit.id,
                )
            )

    async def session_override():
        async with factory() as session:
            yield session

    async def identity():
        return UserContext(subject=subjects[0], roles=["MAIL_OFFICE", "ROUTING_AUTHORITY"])

    overrides = main.app.dependency_overrides
    storage = InMemoryStorage()
    monkeypatch.setitem(overrides, get_storage, lambda: storage)
    monkeypatch.setitem(overrides, get_session, session_override)
    monkeypatch.setitem(overrides, current_user, identity)
    try:
        async with AsyncClient(
            transport=ASGITransport(app=main.app), base_url="http://test"
        ) as api:
            yield api, factory, subjects, unit.id
    finally:
        await engine.dispose()


async def race(api, factory, subjects, requests, *, roles=None):
    barrier = asyncio.Barrier(len(requests))
    pids = set()

    async def transaction():
        async with factory() as session:
            pids.add(await session.scalar(text("select pg_backend_pid()")))
            await asyncio.wait_for(barrier.wait(), timeout=10)
            yield session

    async def identity(request: Request):
        return UserContext(
            subject=subjects[int(request.headers["x-test-actor"])],
            roles=roles or ["MAIL_OFFICE", "ROUTING_AUTHORITY"],
        )

    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(main.app.dependency_overrides, get_session, transaction)
        patch.setitem(main.app.dependency_overrides, current_user, identity)
        responses = await asyncio.wait_for(
            asyncio.gather(
                *[
                    api.post(path, json=body, headers={"x-test-actor": str(actor)})
                    for path, body, actor in requests
                ]
            ),
            timeout=20,
        )
    assert len(pids) == len(requests)
    return responses


@pytest.mark.asyncio
async def test_postgres_parallel_numbering_and_duplicate_registration(postgres_client):
    api, factory, subjects, _ = postgres_client
    first, second, third = [await make_signed(api) for _ in range(3)]

    def register(identifier, actor):
        return (f"/api/v1/outgoing/{identifier}/register", {"expected_row_version": 1}, actor)

    pair = await race(api, factory, subjects, [register(first, 0), register(second, 1)])
    assert [response.status_code for response in pair] == [200, 200]
    prefix = f"{get_settings().outgoing_number_prefix}-{datetime.now(UTC).year}-"
    assert {r.json()["official_number"] for r in pair} == {prefix + "000001", prefix + "000002"}
    duplicate = await race(api, factory, subjects, [register(third, 0), register(third, 1)])
    assert sorted(r.status_code for r in duplicate) == [200, 409]
    async with factory() as session:
        assert (
            await session.get(OutgoingDetails, UUID(third))
        ).official_number == prefix + "000003"
        assert (
            await session.scalar(
                select(func.count())
                .select_from(WorkflowEvent)
                .where(
                    WorkflowEvent.correspondence_id == UUID(third),
                    WorkflowEvent.action == "REGISTERED_OFFICIALLY",
                )
            )
            == 1
        )
        assert (
            await session.scalar(
                select(NumberingSequence.last_value).where(
                    NumberingSequence.prefix == get_settings().outgoing_number_prefix
                )
            )
            == 3
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("second_command", ["versions", "submit"])
async def test_postgres_concurrent_draft_operations(postgres_client, second_command):
    api, factory, subjects, _ = postgres_client
    identifier = await make_draft(api)
    path = f"/api/v1/outgoing/{identifier}"
    payload = {"expected_row_version": 1, "content_text": "Premier onglet"}
    other = {"expected_row_version": 1}
    if second_command == "versions":
        other["content_text"] = "Deuxième onglet"
    responses = await race(
        api,
        factory,
        subjects,
        [(path + "/versions", payload, 0), (path + "/" + second_command, other, 0)],
    )
    assert sorted(r.status_code for r in responses) in ([201, 409], [200, 409])
    winner = next(r.json() for r in responses if r.is_success)
    assert winner["row_version"] == 2
    async with factory() as session:
        item = await session.get(Correspondence, UUID(identifier))
        versions = (
            await session.scalars(
                select(DocumentVersion)
                .where(DocumentVersion.correspondence_id == item.id)
                .order_by(DocumentVersion.version_number)
            )
        ).all()
        assert item.row_version == 2 and item.status == winner["status"]
        assert versions[-1].content_text == winner["content_text"]
        assert len(versions) == (1 if item.status == IncomingStatus.PENDING_APPROVAL else 2)


@pytest.mark.asyncio
async def test_postgres_parallel_arrivals_and_assignment(postgres_client):
    api, factory, subjects, unit = postgres_client
    payload = {
        "subject": "Arrivée",
        "sender": {"name": "Service"},
        "received_at": "2026-12-21T10:00:00Z",
    }
    arrivals = await race(
        api, factory, subjects, [("/api/v1/incoming", payload, i) for i in range(2)]
    )
    assert [r.status_code for r in arrivals] == [201, 201]
    prefix = f"{get_settings().incoming_number_prefix}-{datetime.now(UTC).year}-"
    assert {r.json()["reference"] for r in arrivals} == {prefix + "000001", prefix + "000002"}
    identifier = UUID(arrivals[0].json()["id"])
    async with factory.begin() as session:
        item = await session.get(Correspondence, identifier)
        item.status = IncomingStatus.PENDING_ROUTING
    path = f"/api/v1/correspondences/{identifier}/assign"
    command = {"expected_row_version": 1, "organizational_unit_id": str(unit)}
    responses = await race(api, factory, subjects, [(path, command, i) for i in range(2)])
    assert sorted(r.status_code for r in responses) == [200, 409]
    async with factory() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(Assignment)
                .where(Assignment.correspondence_id == identifier)
            )
            == 1
        )


@pytest.mark.asyncio
async def test_postgres_concurrent_dispatch_counts_once_in_unit(postgres_client):
    api, factory, subjects, unit = postgres_client
    identifier = await make_signed(api)
    path = f"/api/v1/outgoing/{identifier}"
    registered = await api.post(path + "/register", json={"expected_row_version": 1})
    assert registered.status_code == 200
    query = {"unit_id": str(unit)}
    before = (await api.get("/api/v1/dashboard", params=query)).json()
    assert (before["to_dispatch"], before["sent"]) == (1, 0)
    payload = {
        "expected_row_version": registered.json()["row_version"],
        "proof_reference": "PREUVE-TEST",
        "dispatched_at": datetime.now(UTC).isoformat(),
    }
    attempts = [(path + "/dispatch", payload, actor) for actor in (0, 1)]
    results = await race(api, factory, subjects, attempts)
    assert sorted(response.status_code for response in results) == [200, 409]
    after = (await api.get("/api/v1/dashboard", params=query)).json()
    assert (after["to_dispatch"], after["sent"]) == (0, 1)
    assert after["by_unit"][0]["sent"] == 1
    assert after["average_dispatch_days"] >= 0


@pytest.mark.asyncio
async def test_postgres_parallel_reopening_and_rearchiving(postgres_client):
    api, factory, subjects, _ = postgres_client
    identifier = await make_signed(api)
    async with factory.begin() as session:
        item = await session.get(Correspondence, UUID(identifier))
        item.status = IncomingStatus.CLOSED
    path = f"/api/v1/correspondences/{identifier}/archive"
    rule = {"retention_rule": "10 ans"}
    assert (await api.post(path, json=rule)).status_code == 200
    for suffix, body, role in [
        ("/reopen", {"reason": "Contrôle"}, "FUNCTIONAL_ADMIN"),
        ("", rule, "MAIL_OFFICE"),
    ]:
        attempts = [(path + suffix, body, i) for i in range(2)]
        responses = await race(api, factory, subjects, attempts, roles=[role])
        assert sorted(r.status_code for r in responses) == [200, 409]
    async with factory() as session:
        events = await session.scalars(
            select(WorkflowEvent.action).filter_by(correspondence_id=UUID(identifier))
        )
        actions = list(events)
        assert actions.count("ARCHIVE_REOPENED") == 1
        assert actions.count("CORRESPONDENCE_ARCHIVED") == 2
