from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from app.db import get_session
from app.main import app
from app.models import (
    ArchiveRecord,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceType,
    Document,
    DocumentSecurityStatus,
    IncomingStatus,
    OcrStatus,
    OrganizationalUnit,
)
from app.schemas import UserContext
from app.security import current_user
from sqlalchemy import select

pytestmark = pytest.mark.asyncio


async def test_archive_filters_pagination_ocr_and_cross_page_links(client):
    async with asynccontextmanager(app.dependency_overrides[get_session])() as session:
        first_unit = await session.scalar(
            select(OrganizationalUnit).where(OrganizationalUnit.code == "BC")
        )
        assert first_unit is not None
        second_unit = OrganizationalUnit(name="Autre unité", code="AUT", level=1)
        session.add(second_unit)
        await session.flush()
        now = datetime.now(UTC)
        first = Correspondence(
            type=CorrespondenceType.INCOMING,
            reference="ARR-ARCH-01",
            subject="Programme pilote",
            status=IncomingStatus.CLOSED_WITH_REPLY,
            responsible_unit_id=first_unit.id,
            archive_status="ARCHIVED",
        )
        reply = Correspondence(
            type=CorrespondenceType.OUTGOING,
            reference="DEP-ARCH-02",
            subject="Réponse pilote",
            status=IncomingStatus.CLOSED,
            responsible_unit_id=first_unit.id,
            archive_status="ARCHIVED",
        )
        third = Correspondence(
            type=CorrespondenceType.INCOMING,
            reference="ARR-ARCH-03",
            subject="Autre dossier",
            status=IncomingStatus.CLOSED_WITHOUT_REPLY,
            responsible_unit_id=first_unit.id,
            archive_status="ARCHIVED",
        )
        foreign = Correspondence(
            type=CorrespondenceType.OUTGOING,
            reference="DEP-ARCH-B",
            subject="Hors périmètre",
            status=IncomingStatus.CLOSED,
            responsible_unit_id=second_unit.id,
            archive_status="ARCHIVED",
        )
        session.add_all([first, reply, third, foreign])
        await session.flush()
        for index, item in enumerate((first, reply, third, foreign)):
            session.add(
                ArchiveRecord(
                    correspondence_id=item.id,
                    retention_rule="10 ans",
                    archived_at=now + timedelta(minutes=index),
                )
            )
        session.add_all(
            [
                CorrespondenceLink(source_id=reply.id, target_id=first.id, relation="REPLY_TO"),
                CorrespondenceLink(source_id=foreign.id, target_id=first.id, relation="REPLY_TO"),
                Document(
                    correspondence_id=first.id,
                    original_filename="scan.pdf",
                    mime_type="application/pdf",
                    size_bytes=10,
                    sha256="a" * 64,
                    storage_key="archive-first",
                    security_status=DocumentSecurityStatus.CLEAN,
                    ocr_status=OcrStatus.COMPLETED,
                    normalized_text="mention documentaire unique",
                ),
                Document(
                    correspondence_id=foreign.id,
                    original_filename="foreign.pdf",
                    mime_type="application/pdf",
                    size_bytes=10,
                    sha256="b" * 64,
                    storage_key="archive-foreign",
                    security_status=DocumentSecurityStatus.CLEAN,
                    ocr_status=OcrStatus.COMPLETED,
                    normalized_text="secret interunite",
                ),
            ]
        )
        await session.commit()

    previous = app.dependency_overrides[current_user]

    async def archive_reader():
        return UserContext(subject="subject-1", roles=["ARCHIVE_READER"], unit_ids=[first_unit.id])

    app.dependency_overrides[current_user] = archive_reader
    try:
        page = await client.get("/api/v1/archive", params={"limit": 1, "offset": 1})
        assert page.status_code == 200
        assert [row["reference"] for row in page.json()] == ["DEP-ARCH-02"]
        linked = await client.get(
            "/api/v1/archive", params={"reference": "ARR-ARCH-01", "limit": 1}
        )
        assert linked.status_code == 200
        assert [row["reference"] for row in linked.json()[0]["links"]] == ["DEP-ARCH-02"]
        assert (
            await client.get("/api/v1/archive", params={"q": "documentaire", "mode": "documents"})
        ).json()[0]["reference"] == "ARR-ARCH-01"
        assert (
            await client.get("/api/v1/archive", params={"q": "interunite", "mode": "documents"})
        ).json() == []
        assert (
            await client.get(
                "/api/v1/archive",
                params={"q": "pilote", "mode": "metadata", "correspondence_type": "OUTGOING"},
            )
        ).json()[0]["reference"] == "DEP-ARCH-02"
        assert (
            await client.get("/api/v1/archive", params={"mode": "documents"})
        ).status_code == 422
    finally:
        app.dependency_overrides[current_user] = previous
