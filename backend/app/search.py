"""Recherche dans le périmètre de lecture fourni par l'API."""

import re
from datetime import UTC, date, datetime, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import ColumnElement, and_, case, func, literal, literal_column, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.document_services import normalize_text
from app.keywords import keyword_match
from app.models import (
    ConfidentialityLevel,
    Contact,
    Correspondence,
    CorrespondenceKeyword,
    CorrespondenceParty,
    CorrespondenceType,
    Dispatch,
    Document,
    DocumentSecurityStatus,
    IncomingDetails,
    IncomingStatus,
    Keyword,
    OcrStatus,
    Priority,
)
from app.schemas import SearchResult

Term = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class SearchFilters(BaseModel):
    q: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
        | None
    ) = None
    mode: Literal["all", "metadata", "documents"] = "all"
    sort: Literal["relevance", "recent", "oldest"] = "recent"
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=50, ge=1, le=100)
    correspondence_type: CorrespondenceType | None = None
    reference: Term | None = None
    external_reference: Term | None = None
    subject: Term | None = None
    keyword: Term | None = None
    sender: Term | None = None
    recipient: Term | None = None
    unit_id: UUID | None = None
    priority: Priority | None = None
    confidentiality: ConfidentialityLevel | None = None
    status: IncomingStatus | None = None
    letter_date: date | None = None
    received_date: date | None = None
    dispatched_date: date | None = None

    @model_validator(mode="after")
    def require_criteria(self) -> "SearchFilters":
        if self.q is None and (
            self.mode == "documents"
            or not self.model_dump(exclude_none=True, exclude={"sort", "mode", "offset", "limit"})
        ):
            raise ValueError("Indiquez un critère ou un terme à rechercher dans le document.")
        return self


def _conditions(filters: SearchFilters) -> list[ColumnElement[bool]]:
    c = Correspondence
    conditions = []
    for field, value in (
        (c.type, filters.correspondence_type),
        (c.priority, filters.priority),
        (c.status, filters.status),
        (c.confidentiality, filters.confidentiality),
        (c.responsible_unit_id, filters.unit_id),
    ):
        if value is not None:
            conditions.append(field == value)
    for field, term in ((c.reference, filters.reference), (c.subject, filters.subject)):
        if term:
            conditions.append(field.icontains(term, autoescape=True))
    if filters.keyword:
        conditions.append(keyword_match(filters.keyword, exact=True))
    if filters.external_reference or filters.received_date:
        detail_conditions = [IncomingDetails.correspondence_id == c.id]
        if filters.external_reference:
            detail_conditions.append(
                IncomingDetails.external_reference.icontains(
                    filters.external_reference, autoescape=True
                )
            )
        if filters.received_date:
            day = filters.received_date
            detail_conditions.append(
                IncomingDetails.received_at.between(
                    datetime.combine(day, time.min, UTC), datetime.combine(day, time.max, UTC)
                )
            )
        conditions.append(
            select(IncomingDetails.correspondence_id).where(*detail_conditions).exists()
        )
    if filters.dispatched_date:
        day = filters.dispatched_date
        conditions.append(
            select(Dispatch.id)
            .where(
                Dispatch.correspondence_id == c.id,
                Dispatch.dispatched_at.between(
                    datetime.combine(day, time.min, UTC), datetime.combine(day, time.max, UTC)
                ),
            )
            .exists()
        )
    for field, day in ((c.letter_date, filters.letter_date),):
        if day:
            conditions.append(
                field.between(
                    datetime.combine(day, time.min, UTC), datetime.combine(day, time.max, UTC)
                )
            )
    for roles, term in [(("SENDER",), filters.sender), (("RECIPIENT", "CC"), filters.recipient)]:
        if term:
            conditions.append(
                select(CorrespondenceParty.id)
                .join(Contact)
                .where(
                    CorrespondenceParty.correspondence_id == c.id,
                    CorrespondenceParty.role.in_(roles),
                    or_(
                        Contact.name.icontains(term, autoescape=True),
                        Contact.organization.icontains(term, autoescape=True),
                    ),
                )
                .correlate_except(CorrespondenceParty, Contact)
                .exists()
            )
    return conditions


def _prefix_tsquery(term: str) -> str:
    """Build a bound tsquery from words only, with a prefix on each word."""
    return " & ".join(f"{word}:*" for word in re.findall(r"\w+", term))


def matching_documents(term: str, postgres: bool):
    text = Document.normalized_text
    if postgres:
        # Même expression que l’index GIN de la migration 0006.
        config = literal_column("'simple'::regconfig")
        vector = func.to_tsvector(config, func.coalesce(text, literal_column("''")))
        query = _prefix_tsquery(term)
        terms = func.to_tsquery(config, query) if query else None
        match = vector.op("@@")(terms) if terms is not None else literal(False)
        rank = func.ts_rank_cd(vector, terms, 32) if terms is not None else literal(0.0)
    else:
        match = and_(*(text.icontains(word, autoescape=True) for word in term.split()))
        rank = literal(0.0)
    return (
        select(
            Document.correspondence_id,
            Document.id,
            rank.label("rank"),
            func.row_number()
            .over(partition_by=Document.correspondence_id, order_by=(rank.desc(), Document.id))
            .label("position"),
        )
        .where(
            Document.security_status == DocumentSecurityStatus.CLEAN,
            Document.ocr_status == OcrStatus.COMPLETED,
            match,
        )
        .subquery()
    )


def _excerpt(text: str, term: str) -> str:
    lowered = text.lower()
    pos = lowered.find(term.lower())
    if pos < 0:
        pos = next((i for word in term.lower().split() if (i := lowered.find(word)) >= 0), 0)
    start = max(0, pos - min(75, max(0, 238 - len(term))))
    end = start + 238
    return ("…" if start else "") + text[start:end] + ("…" if len(text) > end else "")


async def search(
    session: AsyncSession, filters: SearchFilters, readable: ColumnElement[bool]
) -> list[SearchResult]:
    c = Correspondence
    q = filters.q or ""
    normalized = normalize_text(q)
    query = select(c).where(readable, *_conditions(filters))
    scores = []
    keyword_label = literal(None)
    if q and filters.mode != "documents":
        keyword_label = (
            select(Keyword.label)
            .join(CorrespondenceKeyword)
            .where(
                CorrespondenceKeyword.correspondence_id == c.id,
                Keyword.normalized_label.icontains(q.casefold(), autoescape=True),
            )
            .order_by(Keyword.normalized_label)
            .limit(1)
            .correlate(c)
            .scalar_subquery()
        )
        scores.extend(
            [
                (func.lower(c.reference) == q.lower(), 5),
                (c.reference.icontains(q, autoescape=True), 4),
                (c.subject.icontains(q, autoescape=True), 3),
                (keyword_label.is_not(None), 2.5),
                (c.summary.icontains(q, autoescape=True), 2),
            ]
        )
    doc_id = literal(None)
    with_documents = bool(normalized) and filters.mode != "metadata"
    if with_documents:
        hits = matching_documents(normalized, session.get_bind().dialect.name == "postgresql")
        query = query.outerjoin(hits, and_(hits.c.correspondence_id == c.id, hits.c.position == 1))
        doc_id = hits.c.id
        scores.append((doc_id.is_not(None), 1 + hits.c.rank))
    if q:
        if not scores:
            return []
        query = query.where(or_(*(condition for condition, _ in scores)))
        if filters.sort == "relevance":
            query = query.order_by(case(*scores, else_=0).desc())
    order = c.updated_at.asc() if filters.sort == "oldest" else c.updated_at.desc()
    page = (
        query.add_columns(doc_id.label("hit"), keyword_label.label("matched_keyword"))
        .order_by(order, c.id)
        .offset(filters.offset)
        .limit(filters.limit)
        .subquery()
    )
    # Seules les pièces de la page autorisée peuvent alimenter les extraits.
    result = select(page)
    if with_documents:
        result = result.add_columns(Document.normalized_text).outerjoin(
            Document, Document.id == page.c.hit
        )
    else:
        result = result.add_columns(literal(None).label("normalized_text"))
    rows = (await session.execute(result)).mappings()
    return [
        SearchResult(
            correspondence_id=row.id,
            correspondence_type=row.type,
            reference=row.reference,
            subject=row.subject,
            status=row.status.value,
            snippet=_excerpt(row.normalized_text, normalized)
            if row.normalized_text
            else _excerpt(row.matched_keyword or row.summary or row.subject, q),
            snippet_source="document" if row.normalized_text else "metadata",
        )
        for row in rows
    ]
