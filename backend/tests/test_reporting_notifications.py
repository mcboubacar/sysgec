import csv
import io
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    AuditLog,
    Correspondence,
    CorrespondenceType,
    Dispatch,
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
from openpyxl import load_workbook
from sqlalchemy import func, select

from signed_sample import add_signed_version

pytestmark = pytest.mark.asyncio
DAY = datetime(2025, 3, 10, 10, tzinfo=UTC)
DASHBOARD = "/api/v1/dashboard"
EXPORT = "/api/v1/reports/correspondences/export"
NOTICES = "/api/v1/notifications"


def db_session():
    return asynccontextmanager(app.dependency_overrides[get_session])()


async def test_sent_counts_first_proven_dispatch_only_and_filters_by_actual_date(client):
    async with db_session() as session:
        unit = await session.scalar(select(OrganizationalUnit.id))
        other = OrganizationalUnit(code="EXT", name="Autre service")
        session.add(other)
        await session.flush()
        for ref, status, proofs in [
            ("DRAFT", "DRAFT", []),
            ("WAIT", "REGISTERED", []),
            ("SIGNED", "SIGNED", []),
            ("SENT", "DISPATCHED", [(DAY, "A"), (DAY + timedelta(days=3), "B")]),
            ("CLOSED", "CLOSED", [(DAY, "C")]),
            ("MISSING", "DISPATCHED", []),
            ("BLANK", "DISPATCHED", [(DAY, "   ")]),
            ("FUTURE", "DISPATCHED", [(datetime.now(UTC) + timedelta(days=1), "D")]),
            ("CANCELLED", "CANCELLED", [(DAY, "E")]),
        ]:
            row = Correspondence(
                reference=ref,
                type=CorrespondenceType.OUTGOING,
                subject="=1+1" if ref == "SENT" else ref,
                status=IncomingStatus(status),
                registered_at=DAY - timedelta(days=7),
                responsible_unit_id=other.id if ref == "CLOSED" else unit,
                closed_at=DAY + timedelta(days=5) if status == "CLOSED" else None,
            )
            session.add(row)
            await session.flush()
            for when, proof in proofs:
                session.add(
                    Dispatch(correspondence_id=row.id, dispatched_at=when, proof_reference=proof)
                )
            if ref == "SENT":
                session.add(
                    WorkflowEvent(
                        correspondence_id=row.id,
                        action="REGISTERED_OFFICIALLY",
                        new_status="REGISTERED",
                        created_at=DAY - timedelta(hours=12),
                    )
                )
        await session.commit()
    summary = (await client.get(DASHBOARD)).json()
    assert summary["sent"] == 2 and summary["to_dispatch"] == 1
    assert summary["average_dispatch_days"] == 0.5
    assert summary["average_processing_days"] is None
    assert sorted(item["sent"] for item in summary["by_unit"]) == [1, 1]
    bounds = {"period_start": "2025-03-10T12:00:00+02:00", "period_end": DAY.isoformat()}
    result = (await client.get(DASHBOARD, params=bounds | {"unit_id": str(unit)})).json()
    assert result["sent"] == 1 and result["to_dispatch"] == 0
    assert len(result["by_unit"]) == 1 and result["by_unit"][0]["sent"] == 1
    after = await client.get(
        DASHBOARD, params={"period_start": (DAY + timedelta(seconds=1)).isoformat()}
    )
    assert after.json()["sent"] == 0
    for path in (DASHBOARD, EXPORT):
        assert (
            await client.get(
                path, params={"period_start": "2025-03-11", "period_end": "2025-03-10"}
            )
        ).status_code == 422
    csv_data = await client.get(EXPORT, params=bounds)
    exported = list(csv.DictReader(io.StringIO(csv_data.text)))
    assert sorted(item["reference"] for item in exported) == ["CLOSED", "SENT"]
    assert all(item["dispatched_at"].startswith("2025-03-10T10:00:00") for item in exported)
    assert next(item["subject"] for item in exported if item["reference"] == "SENT") == "'=1+1"
    xlsx = await client.get(EXPORT, params=bounds | {"format": "xlsx"})
    book = load_workbook(io.BytesIO(xlsx.content), read_only=True)
    headers, *data = list(book.active.values)
    assert headers[-1] == "dispatched_at"
    assert sorted(row[0] for row in data) == ["CLOSED", "SENT"]
    assert next(row[2] for row in data if row[0] == "SENT") == "'=1+1"
    book.close()


async def test_processing_days_and_overdue_exclude_closed_and_cancelled(client):
    async with db_session() as session:
        for status, days in [
            ("CLOSED_WITH_REPLY", 1),
            ("CLOSED_WITHOUT_REPLY", 3),
            ("IN_PROGRESS", None),
            ("CANCELLED", None),
        ]:
            session.add(
                Correspondence(
                    type=CorrespondenceType.INCOMING,
                    reference=status,
                    subject=status,
                    status=IncomingStatus(status),
                    registered_at=DAY,
                    due_at=DAY + timedelta(days=1),
                    closed_at=DAY + timedelta(days=days) if days else None,
                )
            )
        await session.commit()
    result = (await client.get(DASHBOARD)).json()
    assert result["received"] == 4 and result["sent"] == 0
    assert result["overdue"] == result["in_progress"] == 1
    assert result["average_processing_days"] == 2
    assert result["on_time_rate"] == 50
    assert result["average_dispatch_days"] is None
    assert result["by_unit"][0]["open"] == result["by_unit"][0]["overdue"] == 1


async def test_registration_notifies_then_dispatch_counts_and_closure_preserves_count(client):
    response = await client.post(
        "/api/v1/outgoing",
        json={"subject": "Départ", "draft_text": "Projet", "recipients": [{"name": "Service"}]},
    )
    identifier = UUID(response.json()["id"])
    async with db_session() as session:
        actor = await session.scalar(select(User))
        unit = actor.organizational_unit_id
        role = Role(code=RoleCode.MAIL_OFFICE, name="Bureau")
        session.add(role)
        await session.flush()
        session.add(UserRoleScope(user_id=actor.id, role_id=role.id, organizational_unit_id=unit))
        row = await session.get(Correspondence, identifier)
        assert row.responsible_unit_id == unit
        await add_signed_version(session, row)
        await session.commit()
    path = f"/api/v1/outgoing/{identifier}"
    for status in [200, 409]:
        assert (
            await client.post(path + "/register", json={"expected_row_version": 1})
        ).status_code == status
    [notice] = (await client.get(NOTICES)).json()
    assert notice["notification_type"] == "READY_TO_DISPATCH"
    assert notice["correspondence_id"] == str(identifier)
    before = (await client.get(DASHBOARD)).json()
    assert (before["sent"], before["to_dispatch"]) == (0, 1)
    payload = {
        "expected_row_version": 2,
        "proof_reference": "ABC",
        "dispatched_at": datetime.now(timezone(timedelta(hours=3))).isoformat(),
    }
    for invalid in [
        {"proof_reference": "   "},
        {"dispatched_at": "2025-03-03T12:00:00"},
        {"dispatched_at": (datetime.now(UTC) + timedelta(days=1)).isoformat()},
    ]:
        assert (await client.post(path + "/dispatch", json=payload | invalid)).status_code == 422
    assert (await client.post(path + "/dispatch", json=payload)).status_code == 200
    assert (await client.get(DASHBOARD)).json()["sent"] == 1
    assert (await client.post(path + "/close", json={"expected_row_version": 3})).status_code == 200
    after = (await client.get(DASHBOARD, params={"unit_id": str(unit)})).json()
    assert (after["sent"], after["to_dispatch"]) == (1, 0)
    assert after["by_unit"][0]["sent"] == 1
    assert {n["notification_type"] for n in (await client.get(NOTICES)).json()} == {
        "DISPATCH",
        "READY_TO_DISPATCH",
    }


async def test_unread_count_is_personal_unpaginated_and_read_is_idempotent(client):
    async with db_session() as session:
        actor = await session.scalar(select(User))
        unit = actor.organizational_unit_id
        hidden = Correspondence(
            type=CorrespondenceType.INCOMING, reference="HIDDEN", subject="Invisible"
        )
        peer = User(
            oidc_subject="peer",
            email="peer@example.test",
            display_name="Pair",
            organizational_unit_id=unit,
        )
        session.add_all([hidden, peer])
        await session.flush()
        for i in range(65):
            session.add(
                Notification(
                    recipient_user_id=peer.id if i == 0 else actor.id,
                    notification_type="ASSIGNMENT",
                    title="Test",
                    message="Test",
                    correspondence_id=hidden.id if i == 1 else None,
                    read_at=DAY if i == 2 else None,
                )
            )
        await session.commit()

    async def officer():
        return UserContext(subject="subject-1", roles=["CASE_OFFICER"], unit_ids=[unit])

    app.dependency_overrides[current_user] = officer
    assert (await client.get(NOTICES + "/unread-count")).json() == 62
    rows = (await client.get(NOTICES, params={"unread_only": True})).json()
    assert len(rows) == 50
    url = f"{NOTICES}/{rows[0]['id']}/read"
    first = (await client.post(url)).json()
    assert first["read_at"] and (await client.post(url)).json()["read_at"] == first["read_at"]
    assert (await client.get(NOTICES + "/unread-count")).json() == 61
    async with db_session() as session:
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditLog)
                .where(AuditLog.action == "NOTIFICATION_READ")
            )
            == 1
        )
    assert (await client.get(DASHBOARD, params={"unit_id": str(uuid4())})).status_code == 403
