from contextlib import asynccontextmanager
from uuid import UUID, uuid4

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentKind,
    AuditLog,
    ConfidentialityLevel,
    Correspondence,
    IncomingStatus,
    OrganizationalUnit,
    User,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import func, select

pytestmark = pytest.mark.asyncio
API = "/api/v1"
INCOMING = {
    "subject": "Courrier de contrôle",
    "received_at": "2026-01-02T12:00:00Z",
    "sender": {"name": "Expéditeur"},
}
DRAFT = {"subject": "Départ", "draft_text": "Projet", "recipients": [{"name": "Service"}]}


def db_session():
    return asynccontextmanager(app.dependency_overrides[get_session])()


def sign_in(role: str, unit: UUID) -> None:
    async def identity() -> UserContext:
        return UserContext(subject="subject-1", roles=[role], unit_ids=[unit])

    app.dependency_overrides[current_user] = identity


@pytest.mark.parametrize(
    ("role", "access"),
    [
        ("UNIT_MANAGER", {"incoming", "tasks", "outgoing", "search"}),
        ("ARCHIVE_READER", {"archives"}),
        ("SYSTEM_ADMIN", {"identities"}),
    ],
)
async def test_profile_navigation_and_direct_requests(client, role, access):
    async with db_session() as session:
        unit = await session.scalar(select(OrganizationalUnit.id))
    sign_in(role, unit)
    me = await client.get(f"{API}/me")
    assert me.status_code == 200
    assert me.json()["can_create_outgoing"] is (role == "UNIT_MANAGER")
    assert {key for key, value in me.json()["access"].items() if value} == access
    for path in ("notifications", "notifications/unread-count"):
        assert (await client.get(f"{API}/{path}")).status_code == 200
    for path in ("admin/role-scopes", "admin/audit"):
        assert (await client.get(f"{API}/{path}")).status_code == 403
    for path in (
        "incoming",
        "tasks/me",
        "outgoing",
        "search?q=controle",
        "dashboard",
        "reports/correspondences/export",
    ):
        response = await client.get(f"{API}/{path}")
        assert response.status_code == (200 if role == "UNIT_MANAGER" else 403), path
    assert (await client.get(f"{API}/archive")).status_code == (
        200 if role == "ARCHIVE_READER" else 403
    )
    assert (await client.post(f"{API}/incoming", json=INCOMING)).status_code == 403
    unit_data = {"name": "Nouvelle direction", "code": "NOUV"}
    assert (await client.post(f"{API}/organization/units", json=unit_data)).status_code == 403
    draft = await client.post(f"{API}/outgoing", json=DRAFT)
    assert draft.status_code == (201 if role == "UNIT_MANAGER" else 403)
    if role == "UNIT_MANAGER":
        approval = await client.post(
            f"{API}/outgoing/{draft.json()['id']}/approve", json={"expected_row_version": 1}
        )
        assert approval.status_code == 403
        for path in ("dashboard", "reports/correspondences/export"):
            assert (await client.get(f"{API}/{path}?unit_id={uuid4()}")).status_code == 403
    async with db_session() as session:
        assert await session.scalar(select(func.count()).select_from(Correspondence)) == int(
            role == "UNIT_MANAGER"
        )
        actions = set(
            await session.scalars(
                select(AuditLog.action)
                .join(User, User.id == AuditLog.actor_user_id)
                .where(User.oidc_subject == "subject-1")
            )
        )
        assert {"ADMIN_READ_DENIED", "CREATE_INCOMING_DENIED", "CREATE_UNIT_DENIED"} <= actions
        if role != "UNIT_MANAGER":
            assert "OUTGOING_CREATE_DENIED" in actions


@pytest.mark.parametrize(
    ("role", "scope", "expected"),
    [
        ("UNIT_MANAGER", "unit", 200),
        ("UNIT_MANAGER", "outside", 403),
        ("UNIT_MANAGER", "confidential", 403),
        ("ARCHIVE_READER", "unit", 403),
        ("SYSTEM_ADMIN", "unit", 403),
    ],
)
async def test_processing_requires_role_unit_and_clearance(client, role, scope, expected):
    created = await client.post(f"{API}/incoming", json=INCOMING)
    identifier = UUID(created.json()["id"])
    async with db_session() as session:
        unit = await session.scalar(select(OrganizationalUnit.id))
        item = await session.get(Correspondence, identifier)
        item.status = IncomingStatus.ASSIGNED
        item.responsible_unit_id = unit
        if scope == "confidential":
            item.confidentiality = ConfidentialityLevel.CONFIDENTIAL
        session.add(
            Assignment(
                correspondence_id=identifier,
                organizational_unit_id=unit,
                kind=AssignmentKind.RESPONSIBLE,
            )
        )
        await session.commit()
    sign_in(role, uuid4() if scope == "outside" else unit)
    path = f"{API}/correspondences/{identifier}"
    for suffix in ("", "/history"):
        assert (await client.get(path + suffix)).status_code == expected
    result = await client.post(path + "/start", json={"expected_row_version": 1})
    assert result.status_code == expected
    async with db_session() as session:
        item = await session.get(Correspondence, identifier)
        assert item.status == (
            IncomingStatus.IN_PROGRESS if expected == 200 else IncomingStatus.ASSIGNED
        )
        assert item.row_version == (2 if expected == 200 else 1)


async def test_archive_reader_only_downloads_normal_documents_in_scope(client):
    async with db_session() as session:
        unit = await session.scalar(select(OrganizationalUnit.id))
        other = OrganizationalUnit(name="Autre direction", code="EXT")
        session.add(other)
        await session.commit()
    pdf = b"%PDF-1.4\n"
    files = {"file": ("scan.pdf", pdf, "application/pdf")}
    identifiers = []
    for target, level in (
        (unit, ConfidentialityLevel.NORMAL),
        (other.id, ConfidentialityLevel.NORMAL),
        (unit, ConfidentialityLevel.CONFIDENTIAL),
    ):
        created = await client.post(f"{API}/incoming", json=INCOMING)
        identifier = UUID(created.json()["id"])
        identifiers.append(identifier)
        async with db_session() as session:
            item = await session.get(Correspondence, identifier)
            item.status = IncomingStatus.CLOSED_WITHOUT_REPLY
            item.responsible_unit_id = target
            item.confidentiality = level
            await session.commit()
        if level != ConfidentialityLevel.NORMAL:
            sign_in("MAIL_OFFICE", unit)

            async def cleared_mail_office():
                return UserContext(
                    subject="subject-1",
                    roles=["MAIL_OFFICE", "CLEARANCE_CONFIDENTIAL"],
                    unit_ids=[unit],
                )

            app.dependency_overrides[current_user] = cleared_mail_office
        archive = await client.post(
            f"{API}/correspondences/{identifier}/archive",
            json={"retention_rule": "Recette", "missing_document_reason": "Fonds papier"},
        )
        assert archive.status_code == 200
        assert (
            await client.post(f"{API}/archive/{identifier}/document", files=files)
        ).status_code == 204

    allowed, *hidden = identifiers
    sign_in("ARCHIVE_READER", unit)
    listed = await client.get(f"{API}/archive")
    [record] = listed.json()
    assert record["correspondence_id"] == str(allowed)
    assert record["can_add_final_scan"] is False
    document = f"{API}/archive/{allowed}/document"
    response = await client.get(document)
    assert response.status_code == 200 and response.content == pdf
    for identifier in hidden:
        expected = 403 if identifier == identifiers[2] else 404
        assert (await client.get(f"{API}/archive/{identifier}/document")).status_code == expected
    for role in ("ARCHIVE_READER", "SYSTEM_ADMIN", "UNIT_MANAGER"):
        sign_in(role, unit)
        if role != "ARCHIVE_READER":
            assert (await client.get(document)).status_code == 403
        assert (await client.post(document, files=files)).status_code == 403
        path = f"{API}/correspondences/{allowed}/archive"
        assert (await client.post(path, json={"retention_rule": "Recette"})).status_code == 403
        assert (await client.post(path + "/reopen", json={"reason": "Recette"})).status_code == 403
    async with db_session() as session:
        assert (await session.get(Correspondence, allowed)).archive_status == "ARCHIVED"
        actor_id = await session.scalar(select(User.id).filter_by(oidc_subject="subject-1"))
        events = list(
            await session.scalars(select(AuditLog).where(AuditLog.actor_user_id == actor_id))
        )
        inaccessible = [e.resource_id for e in events if e.action == "ARCHIVE_DOCUMENT_UNAVAILABLE"]
        assert inaccessible == [str(hidden[0])]
        assert any(
            event.action == "CONFIDENTIALITY_ACCESS_DENIED"
            and event.resource_id == str(hidden[1])
            for event in events
        )
        assert sum(e.action == "ARCHIVE_DOCUMENT_READ" for e in events) == 1
        for action, count in (
            ("ARCHIVE_CORRESPONDENCE_DENIED", 3),
            ("REOPEN_ARCHIVE_DENIED", 3),
            ("ADD_ARCHIVED_SCAN_DENIED", 3),
            ("DOWNLOAD_ARCHIVED_DOCUMENT_DENIED", 2),
        ):
            assert [e.resource_id for e in events if e.action == action] == [str(allowed)] * count


@pytest.mark.parametrize(
    ("role", "status", "event"),
    [
        ("UNIT_MANAGER", 403, "LIST_ARCHIVE_DENIED"),
        ("SYSTEM_ADMIN", 403, "LIST_ARCHIVE_DENIED"),
        ("ARCHIVE_READER", 200, "ARCHIVE_LISTED"),
        ("MAIL_OFFICE", 200, "ARCHIVE_LISTED"),
    ],
)
async def test_archive_list_audits_exact_actor_once(client, role, status, event):
    async with db_session() as session:
        actor = await session.scalar(select(User).filter_by(oidc_subject="subject-1"))
    sign_in(role, actor.organizational_unit_id)
    assert (await client.get(f"{API}/archive")).status_code == status
    async with db_session() as session:
        [entry] = (await session.scalars(select(AuditLog).filter_by(resource_type="archive"))).all()
        assert entry.action == event
        assert entry.actor_user_id == actor.id
        assert entry.resource_id is None
        assert entry.metadata_json is None
