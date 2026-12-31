"""Classification explicite des courriers, indépendante du texte OCR."""

import re
import unicodedata
import uuid

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Correspondence, CorrespondenceKeyword, Keyword


def normalized_keyword(value: str) -> tuple[str, str]:
    label = " ".join(unicodedata.normalize("NFKC", value).split())
    normalized = label.casefold()
    if not label or len(label) > 100 or len(normalized) > 100:
        raise ValueError("Chaque mot-clé doit comporter de 1 à 100 caractères")
    return label, normalized


def keyword_match(value: str, *, exact: bool = False):
    normalized = re.sub(r"\s+", " ", unicodedata.normalize("NFKC", value)).strip().casefold()
    condition = (
        Keyword.normalized_label == normalized
        if exact
        else Keyword.normalized_label.icontains(normalized, autoescape=True)
    )
    return Correspondence.id.in_(
        select(CorrespondenceKeyword.correspondence_id).join(Keyword).where(condition)
    )


async def list_keywords(session: AsyncSession, correspondence_id: uuid.UUID) -> list[str]:
    labels = await session.scalars(
        select(Keyword.label)
        .join(CorrespondenceKeyword)
        .where(CorrespondenceKeyword.correspondence_id == correspondence_id)
        .order_by(Keyword.normalized_label)
    )
    return list(labels)


async def replace_keywords(
    session: AsyncSession, correspondence_id: uuid.UUID, values: list[str]
) -> tuple[list[str], bool]:
    unique = {normalized: label for label, normalized in map(normalized_keyword, values)}
    current = await session.scalars(
        select(Keyword.normalized_label)
        .join(CorrespondenceKeyword)
        .where(CorrespondenceKeyword.correspondence_id == correspondence_id)
    )
    if set(current) == set(unique):
        return await list_keywords(session, correspondence_id), False
    insert = postgres_insert if session.get_bind().dialect.name == "postgresql" else sqlite_insert
    for normalized, label in unique.items():
        await session.execute(
            insert(Keyword)
            .values(id=uuid.uuid4(), label=label, normalized_label=normalized)
            .on_conflict_do_nothing(index_elements=[Keyword.normalized_label])
        )
    await session.execute(
        delete(CorrespondenceKeyword).where(
            CorrespondenceKeyword.correspondence_id == correspondence_id
        )
    )
    if unique:
        rows = await session.execute(select(Keyword.id).where(Keyword.normalized_label.in_(unique)))
        session.add_all(
            CorrespondenceKeyword(correspondence_id=correspondence_id, keyword_id=keyword_id)
            for keyword_id in rows.scalars()
        )
    return await list_keywords(session, correspondence_id), True
