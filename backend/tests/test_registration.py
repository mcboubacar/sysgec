from uuid import UUID

import pytest
from app.document_services import get_storage, sha256
from app.main import app
from app.models import (
    AuditLog,
    Correspondence,
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    IncomingStatus,
    Notification,
    NumberingSequence,
    OutgoingDetails,
    Signature,
    WorkflowEvent,
)
from botocore.exceptions import ClientError
from sqlalchemy import select

from test_transactional_workflow import make_draft, make_signed, session_for_test


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault",
    [
        "demo",
        "signature",
        "object",
        "wrong-key",
        "other-mail",
        "quarantine",
        "digest",
        "size",
        "mime",
        "unlocked",
        "no-scan",
        "no-archive",
        "invalid-pdf",
        "signer",
        "no-such-key",
        "unavailable",
        "no-version",
        "wrong-signature",
    ],
)
async def test_registration_rejects_invalid_deposit(client, fault, monkeypatch):
    identifier = UUID(await make_signed(client))
    other = UUID(await make_draft(client))
    storage = app.dependency_overrides[get_storage]()
    async with session_for_test() as session:
        v = await session.scalar(
            select(DocumentVersion).where(
                DocumentVersion.correspondence_id == identifier, DocumentVersion.version_number == 2
            )
        )
        doc = await session.get(Document, v.document_id)
        sig = await session.scalar(select(Signature))
        if fault == "demo":
            v.document_id = None
            v.storage_key = "demo/signe-0002.pdf"
            await session.delete(sig)
        elif fault == "signature":
            await session.delete(sig)
        elif fault == "object":
            storage.objects.clear()
        elif fault == "wrong-key":
            v.storage_key = "other.pdf"
        elif fault == "other-mail":
            doc.correspondence_id = other
        elif fault == "quarantine":
            doc.security_status = DocumentSecurityStatus.QUARANTINED
        elif fault == "digest":
            doc.sha256 = "0" * 64
        elif fault == "size":
            doc.size_bytes += 1
        elif fault == "mime":
            doc.mime_type = "image/png"
        elif fault == "unlocked":
            v.is_locked = False
        elif fault == "no-scan":
            v.scanned_at = None
        elif fault == "no-archive":
            v.archived_at = None
        elif fault == "invalid-pdf":
            content = b"%PDF-1.4\n"
            storage.put(doc.storage_key, content, doc.mime_type)
            doc.sha256, doc.size_bytes = sha256(content), len(content)
        elif fault == "signer":
            sig.signer_user_id = None
        elif fault == "wrong-signature":
            sig.signed_document_reference = "elsewhere.pdf"
        elif fault == "no-version":
            await session.delete(sig)
            for version in await session.scalars(
                select(DocumentVersion).where(DocumentVersion.correspondence_id == identifier)
            ):
                await session.delete(version)
        else:

            def fail(key):
                code = "NoSuchKey" if fault == "no-such-key" else "ServiceUnavailable"
                raise ClientError({"Error": {"Code": code}}, "GetObject")

            monkeypatch.setattr(storage, "get", fail)
        await session.commit()
    r = await client.post(
        f"/api/v1/outgoing/{identifier}/register", json={"expected_row_version": 1}
    )
    assert r.status_code == (503 if fault == "unavailable" else 409)
    async with session_for_test() as session:
        item = await session.get(Correspondence, identifier)
        assert (item.status, item.row_version) == (IncomingStatus.SIGNED, 1)
        assert (await session.get(OutgoingDetails, identifier)).official_number is None
        assert await session.scalar(select(NumberingSequence)) is None
        assert await session.scalar(select(Notification)) is None
        assert (
            await session.scalar(
                select(WorkflowEvent).where(WorkflowEvent.action == "REGISTERED_OFFICIALLY")
            )
            is None
        )
        action = (
            "REGISTRATION_STORAGE_UNAVAILABLE"
            if fault == "unavailable"
            else "REGISTRATION_INVALID_SCAN"
        )
        assert (
            await session.scalar(
                select(AuditLog).where(
                    AuditLog.action == action, AuditLog.resource_id == str(identifier)
                )
            )
            is not None
        )
