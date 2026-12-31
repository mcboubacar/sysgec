from contextlib import asynccontextmanager
from uuid import UUID

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    AuditLog,
    ConfidentialityLevel,
    Correspondence,
    DocumentVersion,
    IncomingStatus,
    Notification,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
    WorkflowEvent,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import func, select

pytestmark = pytest.mark.asyncio


def db_session():
    return asynccontextmanager(app.dependency_overrides[get_session])()


async def dossier(client, direction, scope, state=IncomingStatus.ASSIGNED):
    payload = {"subject": "Dossier témoin"}
    if direction == "incoming":
        payload.update(received_at="2026-12-21T10:00:00Z", sender={"name": "Expéditeur"})
    else:
        payload.update(draft_text="Projet initial", recipients=[{"name": "Destinataire"}])
    response = await client.post(f"/api/v1/{direction}", json=payload)
    assert response.status_code == 201
    identifier = UUID(response.json()["id"])
    async with db_session() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        peer = User(
            oidc_subject="peer",
            email="peer@example.test",
            display_name="Collègue",
            organizational_unit_id=unit_id,
        )
        session.add(peer)
        await session.flush()
        item = await session.get(Correspondence, identifier)
        item.responsible_unit_id = unit_id
        if scope in {"restricted", "confidential", "highly_confidential"}:
            item.confidentiality = ConfidentialityLevel[scope.upper()]
        if direction == "incoming":
            item.status = state
            session.add(
                Assignment(
                    correspondence_id=item.id,
                    organizational_unit_id=unit_id,
                    assigned_user_id=peer.id if scope == "peer" else actor.id,
                    purpose=AssignmentPurpose.INFORMATION
                    if scope == "information"
                    else AssignmentPurpose.ACTION,
                    kind=AssignmentKind.COPY if scope == "copy" else AssignmentKind.RESPONSIBLE,
                    status=AssignmentStatus.ENDED if scope == "ended" else AssignmentStatus.ACTIVE,
                )
            )
        elif scope == "peer":
            item.created_by = peer.id
        await session.commit()
    return identifier, unit_id


def as_officer(unit_id):
    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = officer


@pytest.mark.parametrize("scope", ["restricted", "confidential", "highly_confidential"])
async def test_assigned_officer_cannot_read_deferred_confidentiality_levels(client, scope):
    identifier, unit = await dossier(client, "incoming", scope)
    as_officer(unit)
    path = f"/api/v1/correspondences/{identifier}"
    assert (await client.get(path)).status_code == 403
    assert (await client.get(path + "/keywords")).status_code == 404
    assert (await client.get(path + "/links")).status_code == 404
    assert (await client.get("/api/v1/incoming")).json() == []
    assert (await client.get("/api/v1/search", params={"q": "Dossier"})).json() == []


@pytest.mark.parametrize(
    ("scope", "clearance", "allowed"),
    [
        ("restricted", "CLEARANCE_RESTRICTED", True),
        ("confidential", "CLEARANCE_RESTRICTED", False),
        ("confidential", "CLEARANCE_CONFIDENTIAL", True),
        ("highly_confidential", "CLEARANCE_CONFIDENTIAL", False),
        ("highly_confidential", "CLEARANCE_HIGHLY_CONFIDENTIAL", True),
        ("restricted", "CLEARANCE_HIGHLY_CONFIDENTIAL", True),
    ],
)
async def test_sensitive_case_requires_sufficient_clearance(client, scope, clearance, allowed):
    identifier, unit = await dossier(client, "incoming", scope)

    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER", clearance], unit_ids=[unit])

    app.dependency_overrides[current_user] = officer
    path = f"/api/v1/correspondences/{identifier}"
    assert (await client.get(path)).status_code == (200 if allowed else 403)
    visible = (await client.get("/api/v1/search", params={"q": "Dossier"})).json()
    assert [row["correspondence_id"] for row in visible] == ([str(identifier)] if allowed else [])
    unit_view = await client.get("/api/v1/incoming", params={"vue": "entite"})
    assert [row["id"] for row in unit_view.json()] == ([str(identifier)] if allowed else [])
    assert (await client.post(path + "/start", json={"expected_row_version": 1})).status_code == (
        200 if allowed else 403
    )


async def test_sensitive_attachment_requires_clearance_and_named_assignment(client):
    identifier, unit = await dossier(client, "incoming", "confidential")
    path = f"/api/v1/correspondences/{identifier}/attachments"
    file = {"file": ("annexe.pdf", b"%PDF-1.4\n", "application/pdf")}
    as_officer(unit)
    assert (await client.post(path, files=file)).status_code == 403

    async def cleared_officer():
        return UserContext(
            subject="subject-1", roles=["CASE_OFFICER", "CLEARANCE_CONFIDENTIAL"],
            unit_ids=[unit],
        )

    app.dependency_overrides[current_user] = cleared_officer
    assert (await client.post(path, files=file)).status_code == 201


async def test_sensitive_case_still_requires_named_active_assignment(client):
    identifier, unit = await dossier(client, "incoming", "restricted")
    async with db_session() as session:
        assignment = await session.scalar(
            select(Assignment).where(Assignment.correspondence_id == identifier)
        )
        assignment.assigned_user_id = None
        await session.commit()

    async def officer():
        return UserContext(
            subject="subject-1", roles=["CASE_OFFICER", "CLEARANCE_RESTRICTED"], unit_ids=[unit]
        )

    app.dependency_overrides[current_user] = officer
    assert (await client.get(f"/api/v1/correspondences/{identifier}")).status_code == 403
    assert (await client.get("/api/v1/search", params={"q": "Dossier"})).json() == []
    assert (
        await client.post(
            f"/api/v1/correspondences/{identifier}/start", json={"expected_row_version": 1}
        )
    ).status_code == 403


async def test_mail_office_registry_filters_by_clearance_without_assignment(client):
    identifier, _ = await dossier(client, "incoming", "confidential")

    async def mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE"])

    app.dependency_overrides[current_user] = mail_office
    assert (await client.get("/api/v1/incoming")).json() == []

    async def cleared_mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_CONFIDENTIAL"])

    app.dependency_overrides[current_user] = cleared_mail_office
    listed = (await client.get("/api/v1/incoming")).json()
    assert [row["id"] for row in listed] == [str(identifier)]


async def test_sensitive_routing_requires_eligible_named_agent(client):
    identifier, unit = await dossier(
        client, "incoming", "confidential", IncomingStatus.PENDING_ROUTING
    )
    async with db_session() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        role = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        clearance = Role(code=RoleCode.CLEARANCE_CONFIDENTIAL, name="Confidentiel")
        session.add_all([role, clearance])
        await session.flush()
        session.add_all(
            [
                UserRoleScope(user_id=actor.id, role_id=role.id, organizational_unit_id=unit),
                UserRoleScope(user_id=actor.id, role_id=clearance.id, organizational_unit_id=unit),
            ]
        )
        await session.commit()

    async def routing():
        return UserContext(
            subject="subject-1",
            roles=["ROUTING_AUTHORITY", "CLEARANCE_CONFIDENTIAL"],
            unit_ids=[unit],
        )

    app.dependency_overrides[current_user] = routing
    path = f"/api/v1/correspondences/{identifier}"
    candidates = await client.get(path + "/eligible-assignees", params={"unit_id": str(unit)})
    assert candidates.status_code == 200
    assert [person["id"] for person in candidates.json()] == [str(actor.id)]
    payload = {"expected_row_version": 1, "organizational_unit_id": str(unit)}
    assert (await client.post(path + "/assign", json=payload)).status_code == 422
    assert (await client.post(path + "/assign-copy", json=payload)).status_code == 422
    assigned = await client.post(
        path + "/assign", json={**payload, "assigned_user_id": str(actor.id)}
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "ASSIGNED"


async def test_sensitive_reassignment_requires_router_clearance_and_eligible_agent(client):
    identifier, unit = await dossier(client, "incoming", "confidential")
    async with db_session() as session:
        destination = OrganizationalUnit(
            name="Unité suivante", code="NEXT", parent_id=unit, level=2
        )
        outside = OrganizationalUnit(name="Hors périmètre", code="OUT", level=1)
        treatment = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        clearance = Role(code=RoleCode.CLEARANCE_CONFIDENTIAL, name="Confidentiel")
        session.add_all([destination, outside, treatment, clearance])
        await session.flush()
        recipient = User(
            oidc_subject="next-recipient", email="next-recipient@example.test",
            display_name="Agent destinataire", organizational_unit_id=destination.id,
        )
        session.add(recipient)
        await session.flush()
        session.add_all([
            UserRoleScope(
                user_id=recipient.id, role_id=treatment.id, organizational_unit_id=destination.id
            ),
            UserRoleScope(
                user_id=recipient.id, role_id=clearance.id, organizational_unit_id=destination.id
            ),
        ])
        await session.commit()
        destination_id, outside_id, recipient_id = destination.id, outside.id, recipient.id
    path = f"/api/v1/correspondences/{identifier}"
    payload = {
        "expected_row_version": 1,
        "organizational_unit_id": str(destination_id),
    }

    async def uncleared_router():
        return UserContext(subject="subject-1", roles=["ROUTING_AUTHORITY"], unit_ids=[unit])

    app.dependency_overrides[current_user] = uncleared_router
    candidates = await client.get(
        path + "/eligible-assignees", params={"unit_id": str(destination_id)}
    )
    assert candidates.status_code == 403
    forbidden = await client.post(
        path + "/reassign", json={**payload, "assigned_user_id": str(recipient_id)}
    )
    assert forbidden.status_code == 403

    async def cleared_router():
        return UserContext(
            subject="subject-1", roles=["ROUTING_AUTHORITY", "CLEARANCE_CONFIDENTIAL"],
            unit_ids=[unit],
        )

    app.dependency_overrides[current_user] = cleared_router
    outside_scope = await client.post(
        path + "/reassign",
        json={
            **payload,
            "organizational_unit_id": str(outside_id),
            "assigned_user_id": str(recipient_id),
        },
    )
    assert outside_scope.status_code == 403
    assert (await client.post(path + "/reassign", json=payload)).status_code == 422
    ineligible = await client.post(
        path + "/reassign", json={**payload, "assigned_user_id": str(UUID(int=0))}
    )
    assert ineligible.status_code == 400
    moved = await client.post(
        path + "/reassign", json={**payload, "assigned_user_id": str(recipient_id)}
    )
    assert moved.status_code == 200
    assert moved.json()["responsible_unit_id"] == str(destination_id)


async def test_sensitive_reply_inherits_incoming_level(client):
    identifier, unit = await dossier(client, "incoming", "restricted", IncomingStatus.IN_PROGRESS)

    async def officer():
        return UserContext(
            subject="subject-1", roles=["CASE_OFFICER", "CLEARANCE_RESTRICTED"], unit_ids=[unit]
        )

    app.dependency_overrides[current_user] = officer
    response = await client.post(
        "/api/v1/outgoing",
        json={
            "subject": "Réponse sensible",
            "draft_text": "Projet",
            "recipients": [{"name": "Destinataire"}],
            "origin": "REPLY",
            "reply_to_ids": [str(identifier)],
        },
    )
    assert response.status_code == 201
    assert response.json()["confidentiality"] == "RESTRICTED"
    async with db_session() as session:
        outgoing = await session.get(Correspondence, UUID(response.json()["id"]))
        assert outgoing.confidentiality == ConfidentialityLevel.RESTRICTED


@pytest.mark.parametrize("scope", ["peer", "restricted", "ended", "copy", "information"])
@pytest.mark.parametrize(
    ("command", "state", "extra"),
    [
        ("start", IncomingStatus.ASSIGNED, {}),
        ("prepare-reply", IncomingStatus.IN_PROGRESS, {}),
        ("attach-reply", IncomingStatus.PENDING_REPLY, {"official_number": "DEP-TEST"}),
        ("close-with-reply", IncomingStatus.PENDING_REPLY, {"official_number": "DEP-TEST"}),
        ("close-without-reply", IncomingStatus.IN_PROGRESS, {"reason": "Classement"}),
        ("instructions", IncomingStatus.IN_PROGRESS, {"text": "Instruction"}),
    ],
)
async def test_incoming_denied_without_active_responsibility(client, scope, command, state, extra):
    identifier, unit = await dossier(client, "incoming", scope, state)
    as_officer(unit)
    payload = extra if command == "instructions" else {"expected_row_version": 1, **extra}
    response = await client.post(f"/api/v1/correspondences/{identifier}/{command}", json=payload)
    assert response.status_code == 403
    assert "Dossier témoin" not in response.text
    async with db_session() as session:
        item = await session.get(Correspondence, identifier)
        assert (item.status, item.row_version, item.closed_at) == (state, 1, None)
        assert await session.scalar(select(func.count()).select_from(WorkflowEvent)) == 1
        await assert_denial(session, identifier)


async def assert_denial(session, identifier):
    assert await session.scalar(
        select(AuditLog.id)
        .join(User, User.id == AuditLog.actor_user_id)
        .where(
            User.oidc_subject == "subject-1",
            AuditLog.resource_id == str(identifier),
            AuditLog.action.endswith("DENIED"),
        )
    )


@pytest.mark.parametrize("scope", ["peer", "restricted", "own"])
@pytest.mark.parametrize(
    ("command", "payload", "success"),
    [
        ("versions", {"expected_row_version": 1, "content_text": "Nouvelle version"}, 201),
        ("submit", {"expected_row_version": 1}, 200),
    ],
)
async def test_draft_requires_author_and_clearance(client, scope, command, payload, success):
    identifier, unit = await dossier(client, "outgoing", scope)
    as_officer(unit)
    response = await client.post(f"/api/v1/outgoing/{identifier}/{command}", json=payload)
    if scope == "own":
        assert response.status_code == success
        return
    assert response.status_code == 403
    async with db_session() as session:
        item = await session.get(Correspondence, identifier)
        assert (item.status, item.row_version) == (IncomingStatus.DRAFT, 1)
        assert await session.scalar(select(func.count()).select_from(DocumentVersion)) == 1
        await assert_denial(session, identifier)


@pytest.mark.parametrize("direction", ["incoming", "outgoing"])
@pytest.mark.parametrize("scope", ["peer", "restricted", "own"])
async def test_document_search_and_reports_share_visibility(client, direction, scope):
    identifier, unit = await dossier(client, direction, scope)
    path = f"/api/v1/correspondences/{identifier}/documents"
    files = {"file": ("piece.pdf", b"%PDF-1.4\n", "application/pdf")}
    if scope == "restricted":

        async def cleared_mail_office():
            return UserContext(
                subject="subject-1",
                roles=["MAIL_OFFICE", "CLEARANCE_RESTRICTED"],
                unit_ids=[unit],
            )

        app.dependency_overrides[current_user] = cleared_mail_office
    if direction == "outgoing" and scope == "peer":
        assert (await client.post(path, files=files)).status_code == 403

        async def author():
            return UserContext(subject="peer", roles=["UNIT_MANAGER"], unit_ids=[unit])

        app.dependency_overrides[current_user] = author
    uploaded = await client.post(path, files=files)
    assert uploaded.status_code == 201
    document = f"/api/v1/documents/{uploaded.json()['id']}"
    as_officer(unit)
    allowed = scope == "own"
    search = await client.get("/api/v1/search", params={"q": "Dossier"})
    assert search.status_code == 200
    assert [r["correspondence_id"] for r in search.json()] == ([str(identifier)] if allowed else [])
    metadata_search = await client.get(
        "/api/v1/search", params={"q": "Dossier", "mode": "metadata"}
    )
    assert metadata_search.status_code == 200
    assert metadata_search.json() == search.json()
    dashboard = await client.get("/api/v1/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.json()["received"] == int(allowed and direction == "incoming")
    assert dashboard.json()["sent"] == 0  # Un brouillon n’est pas une expédition.
    assert sum(unit["open"] for unit in dashboard.json()["by_unit"]) == int(allowed)
    export = await client.get("/api/v1/reports/correspondences/export")
    assert export.status_code == 200
    assert ("Dossier témoin" in export.text) == allowed
    assert (await client.get(f"{document}/download")).status_code == (200 if allowed else 403)
    assert (await client.post(f"{document}/retry-ocr")).status_code == (200 if allowed else 403)
    assert (await client.post(path, files=files)).status_code == (201 if allowed else 403)
    if not allowed:
        async with db_session() as session:
            await assert_denial(session, identifier)


@pytest.mark.parametrize("role", ["CASE_OFFICER", "UNIT_MANAGER"])
async def test_unscoped_treatment_role_has_no_draft_access(client, role):
    identifier, _ = await dossier(client, "outgoing", "own")

    async def unscoped():
        return UserContext(subject="subject-1", roles=[role])

    app.dependency_overrides[current_user] = unscoped
    path = "/api/v1/outgoing"
    assert (await client.get(path)).status_code == 403
    assert (
        await client.post(
            path,
            json={"subject": "Projet", "draft_text": "Texte", "recipients": [{"name": "Témoin"}]},
        )
    ).status_code == 403
    assert (
        await client.post(f"{path}/{identifier}/submit", json={"expected_row_version": 1})
    ).status_code == 403
    async with db_session() as session:
        await assert_denial(session, identifier)


async def test_personal_assignment_allows_treatment_and_protects_version(client):
    identifier, unit = await dossier(client, "incoming", "own")
    as_officer(unit)
    path = f"/api/v1/correspondences/{identifier}"
    assert (await client.post(f"{path}/start", json={"expected_row_version": 1})).status_code == 200
    payload = {"expected_row_version": 1}
    assert (await client.post(f"{path}/prepare-reply", json=payload)).status_code == 409
    payload["expected_row_version"] = 2
    response = await client.post(f"{path}/prepare-reply", json=payload)
    assert response.status_code == 200
    assert response.json()["status"] == "PENDING_REPLY"


async def test_role_denial_is_audited_before_workflow_validation(client):
    identifier, unit = await dossier(client, "outgoing", "own")
    as_officer(unit)
    response = await client.post(
        f"/api/v1/outgoing/{identifier}/approve", json={"expected_row_version": 1}
    )
    assert response.status_code == 403
    async with db_session() as session:
        await assert_denial(session, identifier)


async def test_notification_withdrawn_when_personal_assignment_ends(client):
    identifier, unit = await dossier(client, "incoming", "own")
    async with db_session() as session:
        item = await session.get(Correspondence, identifier)
        notification = Notification(
            recipient_user_id=item.created_by,
            correspondence_id=identifier,
            notification_type="ASSIGNMENT",
            title="Affectation",
            message=item.reference,
        )
        session.add(notification)
        await session.flush()
        notification_id = notification.id
        await session.commit()
    as_officer(unit)
    path = "/api/v1/notifications"
    assert [row["id"] for row in (await client.get(path)).json()] == [str(notification_id)]
    async with db_session() as session:
        assignment = await session.scalar(
            select(Assignment).where(Assignment.correspondence_id == identifier)
        )
        assignment.status = AssignmentStatus.ENDED
        await session.commit()
    assert (await client.get(path)).json() == []
    assert (await client.post(f"{path}/{notification_id}/read")).status_code == 404
    async with db_session() as session:
        assert (await session.get(Notification, notification_id)).read_at is None
        await assert_denial(session, notification_id)


async def test_copy_allows_reading_but_not_document_changes(client):
    identifier, unit = await dossier(client, "incoming", "copy")
    path = f"/api/v1/correspondences/{identifier}/documents"
    files = {"file": ("copie.pdf", b"%PDF-1.4\n", "application/pdf")}
    uploaded = await client.post(path, files=files)
    assert uploaded.status_code == 201
    document = f"/api/v1/documents/{uploaded.json()['id']}"
    as_officer(unit)
    detail = await client.get(f"/api/v1/correspondences/{identifier}")
    assert detail.status_code == 200
    assert detail.json()["can_handle"] is False
    assert detail.json()["can_read_contributions"] is False
    assert (await client.get(document + "/download")).status_code == 200
    assert (await client.post(document + "/retry-ocr")).status_code == 403
    assert (await client.post(path, files=files)).status_code == 403
