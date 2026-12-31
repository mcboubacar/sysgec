"""Contrôles du dépôt manuscrit avant toute attribution de numéro."""

import io

from botocore.exceptions import BotoCoreError, ClientError
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.document_services import StorageBackend, sha256, validate_file
from app.models import (
    Document,
    DocumentSecurityStatus,
    DocumentVersion,
    DocumentVersionKind,
    Signature,
    SignatureMode,
)


class StorageUnavailable(Exception):
    """Le stockage ne permet pas de conclure à l’absence du fichier."""


def _valid_pdf(storage: StorageBackend, document: Document, limit: int) -> bool:
    try:
        content = storage.get(document.storage_key)
    except (KeyError, FileNotFoundError):
        return False
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") in {"NoSuchKey", "404", "NotFound"}:
            return False
        raise StorageUnavailable from exc
    except (BotoCoreError, OSError) as exc:
        raise StorageUnavailable from exc
    if len(content) != document.size_bytes or sha256(content) != document.sha256:
        return False
    try:
        validate_file(document.original_filename, document.mime_type, content, limit)
        reader = PdfReader(io.BytesIO(content))
        return not reader.is_encrypted and len(reader.pages) > 0
    except Exception:
        # Les erreurs d’analyse d'un PDF malformé ne doivent pas exposer son contenu.
        return False


async def valid_signed_deposit(
    session: AsyncSession, version: DocumentVersion, storage: StorageBackend, limit: int
) -> bool:
    if (
        version.kind != DocumentVersionKind.SIGNED
        or not version.is_locked
        or not version.scanned_at
        or not version.archived_at
        or not version.document_id
        or not version.storage_key
        or version.mime_type != "application/pdf"
    ):
        return False
    document = await session.scalar(
        select(Document)
        .join(Signature, Signature.signed_document_reference == Document.storage_key)
        .where(
            Document.id == version.document_id,
            Document.correspondence_id == version.correspondence_id,
            Document.storage_key == version.storage_key,
            Document.security_status == DocumentSecurityStatus.CLEAN,
            Document.mime_type == version.mime_type,
            Document.size_bytes.between(1, limit),
            Signature.correspondence_id == version.correspondence_id,
            Signature.document_version_id == version.id,
            Signature.mode == SignatureMode.MANUSCRIPT_DEPOSIT,
            Signature.signer_user_id.is_not(None),
            Signature.signer_user_id == version.created_by,
        )
        .with_for_update()
    )
    return document is not None and await run_in_threadpool(_valid_pdf, storage, document, limit)
