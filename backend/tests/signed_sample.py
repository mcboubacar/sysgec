import io
from datetime import UTC, datetime
from uuid import uuid4

from app.document_services import document_key, get_storage, sha256
from app.main import app
from app.models import (
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    DocumentVersionKind,
    IncomingStatus,
    Signature,
    SignatureMode,
)
from pypdf import PdfWriter


def sample_pdf():
    buffer = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    writer.write(buffer)
    return buffer.getvalue()


async def add_signed_version(session, item):
    item.status = IncomingStatus.SIGNED
    now = datetime.now(UTC)
    content = sample_pdf()
    identifier = uuid4()
    key = document_key(item.id, identifier, "signe.pdf")
    app.dependency_overrides[get_storage]().put(key, content, "application/pdf")
    document = Document(
        id=identifier,
        correspondence_id=item.id,
        original_filename="signe.pdf",
        storage_key=key,
        size_bytes=len(content),
        sha256=sha256(content),
        security_status=DocumentSecurityStatus.CLEAN,
        mime_type="application/pdf",
    )
    session.add(document)
    await session.flush()
    version = DocumentVersion(
        correspondence_id=item.id,
        version_number=2,
        kind=DocumentVersionKind.SIGNED,
        document_id=document.id,
        storage_key=key,
        mime_type=document.mime_type,
        is_locked=True,
        scanned_at=now,
        archived_at=now,
        created_by=item.created_by,
    )
    session.add(version)
    await session.flush()
    session.add(
        Signature(
            correspondence_id=item.id,
            document_version_id=version.id,
            signer_user_id=item.created_by,
            mode=SignatureMode.MANUSCRIPT_DEPOSIT,
            signed_document_reference=key,
        )
    )
