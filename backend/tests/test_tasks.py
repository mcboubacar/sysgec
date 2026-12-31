from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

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
    ContributionRequest,
    ContributionStatus,
    Correspondence,
    CorrespondenceType,
    Document,
    DocumentSecurityStatus,
    IncomingDetails,
    IncomingStatus,
    Notification,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

TASKS = "/api/v1/tasks/me"


@pytest.mark.asyncio
async def test_my_tasks_workflow_queues_and_combined_pagination(client):
    incoming = CorrespondenceType.INCOMING
    outgoing = CorrespondenceType.OUTGOING
    now = datetime(2026, 12, 21, tzinfo=UTC)
    cases = [
        ("SCAN", incoming, IncomingStatus.REGISTERED),
        ("SUBMIT_ROUTING", incoming, IncomingStatus.REGISTERED),
        ("ROUTING", incoming, IncomingStatus.PENDING_ROUTING),
        ("RESPONSIBLE", incoming, IncomingStatus.IN_PROGRESS),
        ("WAITING", incoming, IncomingStatus.PENDING_CONTRIBUTION),
        ("ARCHIVAL", incoming, IncomingStatus.CLOSED_WITH_REPLY),
        ("ARCHIVED", incoming, IncomingStatus.CLOSED_WITH_REPLY),
        ("REOPENED", incoming, IncomingStatus.CLOSED_WITH_REPLY),
        ("DRAFTING", outgoing, IncomingStatus.RETURNED),
        ("OTHER_DRAFT", outgoing, IncomingStatus.DRAFT),
        ("APPROVAL", outgoing, IncomingStatus.PENDING_APPROVAL),
        ("REQUEST_SIGNATURE", outgoing, IncomingStatus.APPROVED),
        ("SIGNATURE", outgoing, IncomingStatus.PENDING_SIGNATURE),
        ("REGISTRATION", outgoing, IncomingStatus.SIGNED),
        ("DISPATCH", outgoing, IncomingStatus.REGISTERED),
        ("CLOSURE", outgoing, IncomingStatus.DISPATCHED),
    ]
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        records = {
            kind: Correspondence(
                type=direction,
                reference=kind,
                subject=kind,
                status=state,
                created_by=None if kind == "OTHER_DRAFT" else actor.id,
                responsible_unit_id=unit_id,
                due_at=now + timedelta(days=index),
                archive_status=kind if kind in {"ARCHIVED", "REOPENED"} else "ACTIVE",
            )
            for index, (kind, direction, state) in enumerate(cases)
        }
        session.add_all(records.values())
        await session.flush()
        scan = Document(
            correspondence_id=records["SUBMIT_ROUTING"].id,
            original_filename="scan.pdf",
            mime_type="application/pdf",
            size_bytes=1,
            sha256="a" * 64,
            storage_key="scan.pdf",
            security_status=DocumentSecurityStatus.CLEAN,
        )
        session.add(scan)
        await session.flush()
        session.add_all(
            [
                IncomingDetails(correspondence_id=records["SCAN"].id, received_at=now),
                IncomingDetails(
                    correspondence_id=records["SUBMIT_ROUTING"].id,
                    received_at=now,
                    scan_document_id=scan.id,
                    scan_archived_at=now,
                ),
                *[
                    Assignment(
                        correspondence_id=records[kind].id,
                        organizational_unit_id=unit_id,
                        kind=AssignmentKind.RESPONSIBLE,
                        due_at=records[kind].due_at,
                    )
                    for kind in ("RESPONSIBLE", "WAITING")
                ],
            ]
        )
        await session.commit()

    for roles, expected in [
        (["MAIL_OFFICE"], ["SCAN", "ARCHIVAL", "DRAFTING", "REGISTRATION", "DISPATCH", "CLOSURE"]),
        (["ROUTING_AUTHORITY"], ["SUBMIT_ROUTING", "ROUTING"]),
        (["CASE_OFFICER"], ["RESPONSIBLE", "DRAFTING"]),
        (["APPROVER"], ["APPROVAL", "REQUEST_SIGNATURE"]),
        (["SIGNATORY"], ["SIGNATURE"]),
        (
            ["ROUTING_AUTHORITY", "MAIL_OFFICE", "CASE_OFFICER", "SIGNATORY"],
            [
                "SCAN",
                "SUBMIT_ROUTING",
                "ROUTING",
                "RESPONSIBLE",
                "ARCHIVAL",
                "DRAFTING",
                "SIGNATURE",
                "REGISTRATION",
                "DISPATCH",
                "CLOSURE",
            ],
        ),
    ]:

        async def identity():
            return UserContext(subject="subject-1", roles=roles, unit_ids=[unit_id])

        app.dependency_overrides[current_user] = identity
        response = await client.get(TASKS)
        assert response.status_code == 200
        tasks = response.json()
        assert [task["kind"] for task in tasks] == expected
        assert [task["reference"] for task in tasks] == expected
        directions = {kind: direction.value for kind, direction, _ in cases}
        for task in tasks:
            assert task["correspondence_type"] == directions[task["kind"]]
            assert (task["assignment_id"] is not None) == (task["kind"] == "RESPONSIBLE")
        page = await client.get(TASKS, params={"offset": 1, "limit": 4})
        assert page.status_code == 200
        assert page.json() == tasks[1:5]


@pytest.mark.asyncio
async def test_my_tasks_isolate_assignees_units_and_confidentiality(client):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        other_unit = OrganizationalUnit(code="EXT", name="Autre unité")
        peer = User(
            oidc_subject="peer",
            email="peer@example.test",
            display_name="Collègue",
            organizational_unit_id=unit_id,
        )
        session.add_all([other_unit, peer])
        await session.flush()
        cases = {
            "PERSONNEL": {},
            "UNITE": {"assigned_user_id": None},
            "COLLEGUE": {"assigned_user_id": peer.id},
            "HORS-PERIMETRE": {"organizational_unit_id": other_unit.id},
            "ANCIEN": {"status": AssignmentStatus.ENDED},
            "TERMINE": {"status": AssignmentStatus.COMPLETED},
            "INFO": {"purpose": AssignmentPurpose.INFORMATION},
            "COPIE": {"kind": AssignmentKind.COPY},
            "CONFIDENTIEL": {},
            "RESTREINT": {},
            "ANCIEN-RESPONSABLE": {},
        }
        for reference, overrides in cases.items():
            correspondence = Correspondence(
                type=CorrespondenceType.INCOMING,
                reference=reference,
                subject=reference,
                status=IncomingStatus.ASSIGNED,
                responsible_unit_id=(
                    other_unit.id
                    if reference in {"HORS-PERIMETRE", "ANCIEN-RESPONSABLE"}
                    else unit_id
                ),
                confidentiality={
                    "CONFIDENTIEL": ConfidentialityLevel.CONFIDENTIAL,
                    "RESTREINT": ConfidentialityLevel.RESTRICTED,
                }.get(reference, ConfidentialityLevel.NORMAL),
            )
            session.add(correspondence)
            await session.flush()
            values = {
                "kind": AssignmentKind.RESPONSIBLE,
                "assigned_user_id": actor.id,
                "organizational_unit_id": unit_id,
                "due_at": datetime(2026, 12, 23, tzinfo=UTC) if reference == "UNITE" else None,
            }
            session.add(Assignment(correspondence_id=correspondence.id, **(values | overrides)))
        await session.commit()

    async def case_officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = case_officer
    response = await client.get(TASKS)
    assert response.status_code == 200
    assert [task["reference"] for task in response.json()] == ["UNITE", "PERSONNEL"]
    page = await client.get(TASKS, params={"offset": 1, "limit": 1})
    assert page.status_code == 200
    assert page.json() == response.json()[1:]
    assert (await client.get(TASKS, params={"limit": 101})).status_code == 422


@pytest.mark.asyncio
async def test_my_tasks_contribution_requires_an_open_request_for_the_same_unit(client):
    correspondence_ids = {}
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        other_unit = OrganizationalUnit(code="RESP", name="Unité responsable")
        session.add(other_unit)
        await session.flush()
        manager_role = Role(code=RoleCode.UNIT_MANAGER, name="Responsable")
        officer_role = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        responsible = User(
            oidc_subject="responsible",
            email="responsible@example.test",
            display_name="Responsable",
            organizational_unit_id=other_unit.id,
        )
        inactive = User(
            oidc_subject="inactive",
            email="inactive@example.test",
            display_name="Agent inactif",
            organizational_unit_id=other_unit.id,
            is_active=False,
        )
        colleague = User(
            oidc_subject="colleague",
            email="colleague@example.test",
            display_name="Collègue non affecté",
            organizational_unit_id=other_unit.id,
        )
        session.add_all([manager_role, officer_role, responsible, inactive, colleague])
        await session.flush()
        responsible_id = responsible.id
        responsible_unit_id = other_unit.id
        session.add_all(
            [
                UserRoleScope(
                    user_id=user_id, role_id=role_id, organizational_unit_id=other_unit.id
                )
                for user_id, role_id in [
                    (responsible_id, manager_role.id),
                    (responsible_id, officer_role.id),
                    (inactive.id, officer_role.id),
                    (colleague.id, officer_role.id),
                    (actor.id, officer_role.id),
                ]
            ]
        )
        for reference, target_id, status in (
            ("OUVERTE", unit_id, ContributionStatus.REQUESTED),
            ("AUTRE-UNITE", other_unit.id, ContributionStatus.REQUESTED),
            ("CLOTUREE", unit_id, ContributionStatus.COMPLETED),
            ("CONFIDENTIELLE", unit_id, ContributionStatus.REQUESTED),
        ):
            correspondence = Correspondence(
                type=CorrespondenceType.INCOMING,
                reference=reference,
                subject="Demande de contribution",
                status=IncomingStatus.PENDING_CONTRIBUTION,
                responsible_unit_id=other_unit.id,
                confidentiality=(
                    ConfidentialityLevel.CONFIDENTIAL
                    if reference == "CONFIDENTIELLE"
                    else ConfidentialityLevel.NORMAL
                ),
            )
            session.add(correspondence)
            await session.flush()
            correspondence_ids[reference] = correspondence.id
            session.add_all(
                [
                    Assignment(
                        correspondence_id=correspondence.id,
                        organizational_unit_id=other_unit.id,
                        assigned_user_id=responsible_id,
                        kind=AssignmentKind.RESPONSIBLE,
                    ),
                    Assignment(
                        correspondence_id=correspondence.id,
                        organizational_unit_id=unit_id,
                        kind=AssignmentKind.CONTRIBUTION,
                    ),
                    ContributionRequest(
                        correspondence_id=correspondence.id,
                        target_unit_id=target_id,
                        request_text="Texte réservé à la demande.",
                        status=status,
                    ),
                ]
            )
        await session.commit()

    async def unit_manager():
        return UserContext(subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = unit_manager
    response = await client.get(TASKS)
    assert response.status_code == 200
    [task] = response.json()
    assert task["reference"] == "OUVERTE"
    assert task["kind"] == "CONTRIBUTION"
    assert "request_text" not in task

    for reference in ("AUTRE-UNITE", "CLOTUREE", "CONFIDENTIELLE"):
        url = f"/api/v1/correspondences/{correspondence_ids[reference]}"
        assert (await client.get(f"{url}/contribution")).status_code == 403
        denied = await client.post(
            f"{url}/complete-contribution",
            json={"expected_row_version": 1, "response_text": "Réponse refusée"},
        )
        assert denied.status_code == 403

    url = f"/api/v1/correspondences/{correspondence_ids['OUVERTE']}"
    detail = await client.get(f"{url}/contribution")
    assert detail.status_code == 200
    assert detail.json() == {
        "reference": "OUVERTE",
        "subject": "Demande de contribution",
        "request_text": "Texte réservé à la demande.",
        "due_at": None,
        "row_version": 1,
    }
    assert (await client.get(url)).status_code == 403

    async def technical_admin():
        return UserContext(subject="subject-1", roles=["SYSTEM_ADMIN"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = technical_admin
    assert (await client.get(f"{url}/contribution")).status_code == 403
    assert (
        await client.post(
            f"{url}/complete-contribution",
            json={"expected_row_version": 1, "response_text": "Refusée"},
        )
    ).status_code == 403
    app.dependency_overrides[current_user] = unit_manager

    for version, text, expected in [(1, "  ", 422), (2, "Réponse", 409), (1, "Réponse", 204)]:
        completion = await client.post(
            f"{url}/complete-contribution",
            json={"expected_row_version": version, "response_text": text},
        )
        assert completion.status_code == expected
    assert completion.content == b""
    assert (await client.get(TASKS)).json() == []
    assert (await client.get(f"{url}/contribution")).status_code == 403
    second_submit = await client.post(
        f"{url}/complete-contribution",
        json={"expected_row_version": 1, "response_text": "Deuxième réponse"},
    )
    assert second_submit.status_code == 403
    assert (await client.get("/api/v1/notifications")).json() == []

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        persisted = await session.scalar(
            select(ContributionRequest).where(
                ContributionRequest.correspondence_id == correspondence_ids["OUVERTE"]
            )
        )
        assert persisted.status == ContributionStatus.COMPLETED
        assert persisted.response_text == "Réponse"
        [notification] = (await session.scalars(select(Notification))).all()
        assert notification.recipient_user_id == responsible_id
        assert notification.notification_type == "CONTRIBUTION_COMPLETED"
        assert notification.correspondence_id == correspondence_ids["OUVERTE"]
        assert notification.message == "Une contribution au courrier OUVERTE a été transmise."
        notification_id = notification.id
        actions = await session.scalars(select(AuditLog.action))
        assert {
            "CONTRIBUTION_READ",
            "CONTRIBUTION_READ_DENIED",
            "CONTRIBUTION_COMPLETE_DENIED",
            "CONTRIBUTION_COMPLETED",
        } <= set(actions)

    assert (await client.post(f"/api/v1/notifications/{notification_id}/read")).status_code == 404

    async def responsible_user():
        return UserContext(
            subject="responsible", roles=["UNIT_MANAGER"], unit_ids=[responsible_unit_id]
        )

    app.dependency_overrides[current_user] = responsible_user
    visible = await client.get("/api/v1/notifications?unread_only=true")
    assert visible.status_code == 200
    assert [item["id"] for item in visible.json()] == [str(notification_id)]


@pytest.mark.asyncio
async def test_my_tasks_denies_and_audits_an_unauthorized_role(client):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        actor_id = actor.id
        unit_id = actor.organizational_unit_id

    async def technical_admin():
        return UserContext(subject="subject-1", roles=["SYSTEM_ADMIN"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = technical_admin
    assert (await client.get(TASKS)).status_code == 403

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        event = await session.scalar(select(AuditLog).where(AuditLog.action == "MY_TASKS_DENIED"))
        assert event.actor_user_id == actor_id

    del app.dependency_overrides[current_user]
    assert (await client.get(TASKS)).status_code == 401


@pytest.mark.asyncio
async def test_request_contribution_checks_scope_confidentiality_and_version(client):
    ids = {}

    async def cleared_mail_office():
        return UserContext(subject="subject-1", roles=["MAIL_OFFICE", "CLEARANCE_CONFIDENTIAL"])

    app.dependency_overrides[current_user] = cleared_mail_office
    for confidentiality in ("NORMAL", "CONFIDENTIAL"):
        created = await client.post(
            "/api/v1/incoming",
            json={
                "subject": "Demande de contribution",
                "received_at": "2026-12-14T10:00:00Z",
                "confidentiality": confidentiality,
                "sender": {"name": "Expéditeur fictif"},
            },
        )
        assert created.status_code == 201
        ids[confidentiality] = created.json()["id"]

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        target = OrganizationalUnit(code="CONTRIB", name="Unité contributrice")
        inactive = OrganizationalUnit(code="INACT", name="Unité inactive", is_active=False)
        session.add_all([target, inactive])
        await session.flush()
        target_id = target.id
        inactive_id = inactive.id
        role = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        session.add(role)
        await session.flush()
        session.add(
            UserRoleScope(user_id=actor.id, role_id=role.id, organizational_unit_id=target_id)
        )
        for correspondence in await session.scalars(select(Correspondence)):
            correspondence.responsible_unit_id = unit_id
            session.add(
                Assignment(
                    correspondence_id=correspondence.id,
                    organizational_unit_id=unit_id,
                    kind=AssignmentKind.RESPONSIBLE,
                )
            )
            correspondence.status = IncomingStatus.IN_PROGRESS
        await session.commit()

    url = f"/api/v1/correspondences/{ids['NORMAL']}/request-contribution"
    payload = {
        "expected_row_version": 1,
        "target_unit_id": str(target_id),
        "request_text": "  Merci de vérifier le dossier.  ",
        "due_at": "2027-01-15T23:59:59Z",
    }
    assert (await client.post(url, json=payload)).status_code == 403

    async def outside_unit_with_routing_role():
        return UserContext(
            subject="subject-1", roles=["CASE_OFFICER", "ROUTING_AUTHORITY"], unit_ids=[target_id]
        )

    app.dependency_overrides[current_user] = outside_unit_with_routing_role
    assert (await client.post(url, json=payload)).status_code == 403

    async def responsible_manager():
        return UserContext(subject="subject-1", roles=["UNIT_MANAGER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = responsible_manager
    confidential_url = f"/api/v1/correspondences/{ids['CONFIDENTIAL']}/request-contribution"
    assert (await client.post(confidential_url, json=payload)).status_code == 403
    assert (
        await client.post(url, json=payload | {"target_unit_id": str(inactive_id)})
    ).status_code == 400
    assert (await client.post(url, json=payload | {"request_text": "   "})).status_code == 422
    assert (await client.post(url, json=payload | {"expected_row_version": 2})).status_code == 409

    sent = await client.post(url, json=payload)
    assert sent.status_code == 200
    assert sent.json()["status"] == "PENDING_CONTRIBUTION"
    assert (await client.post(url, json=payload)).status_code == 409

    async def contributor():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[target_id])

    app.dependency_overrides[current_user] = contributor
    [task] = (await client.get(TASKS)).json()
    assert task["correspondence_id"] == ids["NORMAL"]
    assert task["kind"] == "CONTRIBUTION"
    detail = await client.get(f"/api/v1/correspondences/{ids['NORMAL']}/contribution")
    assert detail.status_code == 200
    assert detail.json()["request_text"] == "Merci de vérifier le dossier."
    assert detail.json()["due_at"].startswith("2027-01-15T23:59:59")
    [notice] = (await client.get("/api/v1/notifications")).json()
    assert notice["notification_type"] == "CONTRIBUTION_REQUEST"
    assert notice["correspondence_id"] == ids["NORMAL"]
    assert (await client.get(f"/api/v1/correspondences/{ids['NORMAL']}")).status_code == 403

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actions = await session.scalars(select(AuditLog.action))
        assert {"CONTRIBUTION_REQUEST_DENIED", "CONTRIBUTION_REQUESTED"} <= set(actions)


@pytest.mark.asyncio
async def test_contribution_responses_are_visible_only_to_the_responsible_unit(client):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        actor = await session.scalar(select(User).where(User.oidc_subject == "subject-1"))
        unit_id = actor.organizational_unit_id
        target = OrganizationalUnit(code="CONSULT", name="Service consulté")
        session.add(target)
        await session.flush()
        target_id = target.id
        normal = Correspondence(
            type=CorrespondenceType.INCOMING,
            reference="ARR-CONSULT",
            subject="Dossier avec réponse",
            status=IncomingStatus.IN_PROGRESS,
            responsible_unit_id=unit_id,
        )
        restricted = Correspondence(
            type=CorrespondenceType.INCOMING,
            reference="ARR-CONSULT-RESTREINT",
            subject="Dossier de confidentialité restreinte",
            confidentiality=ConfidentialityLevel.RESTRICTED,
            responsible_unit_id=unit_id,
        )
        session.add_all([normal, restricted])
        await session.flush()
        normal_id, restricted_id = normal.id, restricted.id
        for item in (normal, restricted):
            session.add(
                Assignment(
                    correspondence_id=item.id,
                    organizational_unit_id=unit_id,
                    kind=AssignmentKind.RESPONSIBLE,
                )
            )
        completed = datetime(2026, 12, 20, tzinfo=UTC)
        for index, (correspondence_id, status, response) in enumerate(
            [
                (normal_id, ContributionStatus.COMPLETED, "Première réponse"),
                (normal_id, ContributionStatus.COMPLETED, "Réponse récente"),
                (normal_id, ContributionStatus.REQUESTED, "Texte d’une demande ouverte"),
                (normal_id, ContributionStatus.CANCELLED, "Texte d’une demande annulée"),
                (restricted_id, ContributionStatus.COMPLETED, "Réponse restreinte"),
            ]
        ):
            session.add(
                ContributionRequest(
                    correspondence_id=correspondence_id,
                    target_unit_id=target_id,
                    request_text="Demande de test",
                    status=status,
                    response_text=response,
                    completed_at=completed + timedelta(hours=index),
                )
            )
        await session.commit()

    url = f"/api/v1/correspondences/{normal_id}/contribution-responses"
    assert (await client.get(url)).status_code == 403

    async def contributor():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[target_id])

    app.dependency_overrides[current_user] = contributor
    assert (await client.get(url)).status_code == 403

    async def responsible():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit_id])

    app.dependency_overrides[current_user] = responsible
    result = await client.get(url)
    assert result.status_code == 200
    assert [item["response_text"] for item in result.json()] == [
        "Réponse récente",
        "Première réponse",
    ]
    assert result.json()[0]["unit_name"] == "Service consulté"
    assert (await client.get(url, params={"offset": 1, "limit": 1})).json() == result.json()[1:]
    assert (await client.get(url, params={"offset": 2})).json() == []
    confidential = await client.get(
        f"/api/v1/correspondences/{restricted_id}/contribution-responses"
    )
    assert confidential.status_code == 403

    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        events = await session.scalars(
            select(AuditLog.action).where(AuditLog.resource_id == str(normal_id))
        )
        assert {"CONTRIBUTION_RESPONSES_READ", "CONTRIBUTION_RESPONSES_DENIED"} <= set(events)
