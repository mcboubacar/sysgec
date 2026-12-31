import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from app import worker
from app.models import (
    Assignment,
    AssignmentKind,
    AssignmentPurpose,
    AssignmentStatus,
    Base,
    ConfidentialityLevel,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceType,
    IncomingStatus,
    Notification,
    OrganizationalUnit,
    Role,
    RoleCode,
    User,
    UserRoleScope,
)
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

NOW = datetime(2026, 12, 20, 12, tzinfo=UTC)


@pytest.fixture
def deadline_engine(request, tmp_path):
    if getattr(request, "param", "sqlite") == "sqlite":
        engine = create_engine(f"sqlite:///{tmp_path / 'reminders.db'}")
        try:
            yield engine
        finally:
            engine.dispose()
        return

    url = os.getenv("SYSGEC_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("Base de test PostgreSQL dédiée non configurée")
    schema = f"test_deadlines_{uuid4().hex}"
    engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    assert engine.dialect.name == "postgresql"
    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))
    try:
        yield engine
    finally:
        with engine.begin() as connection:
            connection.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def deadline(deadline_engine, monkeypatch):
    class Clock(datetime):
        instant = NOW

        @classmethod
        def now(cls, tz=None):
            return cls.instant.astimezone(tz)

    engine = deadline_engine
    monkeypatch.setattr(worker, "_worker_engine", lambda _url: engine)
    monkeypatch.setattr(worker, "datetime", Clock)
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session, session.begin():
        unit = OrganizationalUnit(name="Direction", code="DIR")
        other = OrganizationalUnit(name="Service extérieur", code="EXT")
        officer = Role(code=RoleCode.CASE_OFFICER, name="Agent")
        manager = Role(code=RoleCode.UNIT_MANAGER, name="Responsable")
        admin = Role(code=RoleCode.SYSTEM_ADMIN, name="Administration")
        session.add_all([unit, other, officer, manager, admin])
        session.flush()

        def account(name, roles, *, home=unit, scope=unit, **options):
            user = User(
                oidc_subject=name,
                email=f"{name}@example.test",
                display_name=name,
                organizational_unit_id=home.id,
                **options,
            )
            session.add(user)
            session.flush()
            for role in roles:
                session.add(
                    UserRoleScope(user_id=user.id, role_id=role.id, organizational_unit_id=scope.id)
                )
            return user.id

        accounts = {
            "officer": account("officer", [officer, manager]),
            "manager": account("manager", [manager]),
            "admin": account("admin", [admin]),
            "disabled": account("disabled", [officer], is_active=False),
            "keycloak": account("keycloak", [officer], keycloak_enabled=False),
            "moved": account("moved", [officer], home=other),
            "wrong_scope": account("wrong_scope", [officer], scope=other),
        }
        mail = Correspondence(
            type=CorrespondenceType.INCOMING,
            reference="ARR-TEST-0001",
            subject="Texte à ne pas transmettre",
            status=IncomingStatus.IN_PROGRESS,
            responsible_unit_id=unit.id,
            due_at=NOW + timedelta(hours=24),
        )
        session.add(mail)
        session.flush()
        assignment = Assignment(
            correspondence_id=mail.id,
            organizational_unit_id=unit.id,
            kind=AssignmentKind.RESPONSIBLE,
        )
        session.add(assignment)
    return engine, mail, assignment, accounts


def notices(engine):
    with Session(engine) as session:
        return session.scalars(select(Notification)).all()


def test_no_responsible_reminder_after_reply_submission(deadline):
    engine, mail, _, _ = deadline
    with Session(engine) as session, session.begin():
        session.get(Correspondence, mail.id).status = IncomingStatus.PENDING_REPLY
        reply = Correspondence(
            type=CorrespondenceType.OUTGOING,
            reference="DEP-TEST",
            subject="Réponse",
            status=IncomingStatus.PENDING_APPROVAL,
        )
        session.add(reply)
        session.flush()
        session.add(CorrespondenceLink(source_id=reply.id, target_id=mail.id, relation="REPLY_TO"))
    assert worker.create_deadline_notifications.run() == 0
    assert not notices(engine)


def test_collective_deadlines_per_recipient_kind_and_rescheduling(deadline):
    engine, mail, _, users = deadline
    run = worker.create_deadline_notifications.run
    assert run() == 2
    assert run() == 0
    eligible = {users["officer"], users["manager"]}
    first = notices(engine)
    assert {row.recipient_user_id for row in first} == eligible
    for row in first:
        assert row.dedupe_key == (
            f"deadline:DUE_SOON:{mail.id}:{mail.due_at.isoformat()}:{row.recipient_user_id}"
        )
        assert mail.subject not in row.message
    worker.datetime.instant = mail.due_at
    assert run() == 0
    worker.datetime.instant += timedelta(seconds=1)
    assert run() == 2
    assert run() == 0
    assert {
        row.recipient_user_id for row in notices(engine) if row.notification_type == "OVERDUE"
    } == eligible
    with Session(engine) as session, session.begin():
        session.get(Correspondence, mail.id).due_at = worker.datetime.instant + timedelta(hours=1)
    assert run() == 2
    assert run() == 0
    assert len(notices(engine)) == 6


@pytest.mark.parametrize("offset", [None, UTC, timezone(timedelta(hours=2))])
def test_global_legacy_key_preserves_read_state_for_only_its_recipient(deadline, offset):
    engine, mail, _, users = deadline
    due = mail.due_at.astimezone(offset) if offset else mail.due_at.replace(tzinfo=None)
    old_key = f"deadline:DUE_SOON:{mail.id}:{due.isoformat()}"
    with Session(engine) as session, session.begin():
        session.add(
            Notification(
                correspondence_id=mail.id,
                recipient_user_id=users["officer"],
                notification_type="DUE_SOON",
                title="Échéance proche",
                message="Rappel antérieur",
                dedupe_key=old_key,
                read_at=NOW,
            )
        )
    assert worker.create_deadline_notifications.run() == 1
    assert worker.create_deadline_notifications.run() == 0
    rows = notices(engine)
    assert len(rows) == 2
    old = next(row for row in rows if row.recipient_user_id == users["officer"])
    assert old.read_at is not None and old.dedupe_key == old_key
    assert next(row for row in rows if row.recipient_user_id == users["manager"]).read_at is None


@pytest.mark.parametrize(
    "account", ["officer", "admin", "disabled", "keycloak", "moved", "wrong_scope"]
)
def test_personal_assignment_never_falls_back_to_the_unit(deadline, account):
    engine, _, assignment, users = deadline
    with Session(engine) as session, session.begin():
        session.get(Assignment, assignment.id).assigned_user_id = users[account]
    expected = [users["officer"]] if account == "officer" else []
    assert worker.create_deadline_notifications.run() == len(expected)
    assert [n.recipient_user_id for n in notices(engine)] == expected


@pytest.mark.parametrize(
    ("model", "field", "value"),
    [
        (Correspondence, "confidentiality", ConfidentialityLevel.RESTRICTED),
        (Correspondence, "type", CorrespondenceType.OUTGOING),
        (Correspondence, "closed_at", NOW),
        (Correspondence, "status", IncomingStatus.CLOSED_WITH_REPLY),
        (Correspondence, "archive_status", "ARCHIVED"),
        (Correspondence, "due_at", None),
        (Correspondence, "due_at", NOW + timedelta(hours=24, seconds=1)),
        (Assignment, "status", AssignmentStatus.ENDED),
        (Assignment, "kind", AssignmentKind.COPY),
        (Assignment, "kind", AssignmentKind.CONTRIBUTION),
        (Assignment, "purpose", AssignmentPurpose.INFORMATION),
        (OrganizationalUnit, "is_active", False),
    ],
)
def test_ineligible_deadlines_are_ignored(deadline, model, field, value):
    engine, mail, assignment, _ = deadline
    ids = {
        Correspondence: mail.id,
        Assignment: assignment.id,
        OrganizationalUnit: mail.responsible_unit_id,
    }
    with Session(engine) as session, session.begin():
        setattr(session.get(model, ids[model]), field, value)
    assert worker.create_deadline_notifications.run() == 0
    assert notices(engine) == []


@pytest.mark.parametrize("deadline_engine", ["sqlite", "postgresql"], indirect=True)
def test_concurrent_workers_count_only_their_own_inserts(deadline, monkeypatch):
    engine, _, _, _ = deadline
    barrier = Barrier(2)
    previous = worker._delivered_deadlines

    def concurrent_read(session, identifiers):
        delivered = previous(session, identifiers)
        barrier.wait(timeout=5)
        return delivered

    monkeypatch.setattr(worker, "_delivered_deadlines", concurrent_read)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker.create_deadline_notifications.run) for _ in range(2)]
        assert sorted(future.result(timeout=10) for future in futures) == [0, 2]
    assert len(notices(engine)) == 2


def test_replay_after_interruption_between_two_recipients(deadline, monkeypatch):
    engine, _, _, users = deadline
    monkeypatch.setattr(worker, "DEADLINE_BATCH_SIZE", 1)
    previous = worker._delivered_deadlines
    calls = 0

    def interrupt_second_batch(session, identifiers):
        nonlocal calls
        calls += 1
        if calls == 2:
            raise RuntimeError("Interruption simulée")
        return previous(session, identifiers)

    monkeypatch.setattr(worker, "_delivered_deadlines", interrupt_second_batch)
    with pytest.raises(RuntimeError, match="Interruption simulée"):
        worker.create_deadline_notifications.run()
    assert len(notices(engine)) == 1
    assert worker.create_deadline_notifications.run() == 1
    assert worker.create_deadline_notifications.run() == 0
    assert {row.recipient_user_id for row in notices(engine)} == {
        users["manager"],
        users["officer"],
    }
