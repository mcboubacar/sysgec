"""Conditions communes aux tâches, aux commandes et aux rappels de réponses."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, SQLColumnExpression, func, select
from sqlalchemy.orm import aliased

from app.confidentiality import level_rank
from app.models import (
    ConfidentialityLevel,
    Correspondence,
    CorrespondenceLink,
    CorrespondenceType,
    Dispatch,
    IncomingStatus,
    OutgoingDetails,
    OutgoingOrigin,
)


def reply_submitted() -> ColumnElement[bool]:
    """Un retour pour correction réouvre le départ, pas le traitement de l'arrivée."""
    reply = aliased(Correspondence)
    return (
        select(CorrespondenceLink.id)
        .join(reply, reply.id == CorrespondenceLink.source_id)
        .where(
            CorrespondenceLink.target_id == Correspondence.id,
            CorrespondenceLink.relation == "REPLY_TO",
            reply.type == CorrespondenceType.OUTGOING,
            reply.status.not_in((IncomingStatus.DRAFT, IncomingStatus.CANCELLED)),
        )
        .correlate(Correspondence)
        .exists()
    )


def closing_replies(
    incoming_id: UUID | SQLColumnExpression[UUID],
    actor_id: UUID,
    visible_levels: tuple[ConfidentialityLevel, ...],
) -> Select:
    """Numéros éligibles à la clôture, sans ouvrir le registre départ de l'auteur."""
    reply = aliased(Correspondence)
    incoming = aliased(Correspondence)
    dispatched = (
        select(Dispatch.id)
        .where(
            Dispatch.correspondence_id == reply.id,
            Dispatch.dispatched_at <= datetime.now(UTC),
            func.length(func.trim(Dispatch.proof_reference)) > 0,
        )
        .exists()
    )
    return (
        select(CorrespondenceLink.id, OutgoingDetails.official_number)
        .select_from(CorrespondenceLink)
        .join(reply, reply.id == CorrespondenceLink.source_id)
        .join(incoming, incoming.id == CorrespondenceLink.target_id)
        .join(OutgoingDetails, OutgoingDetails.correspondence_id == reply.id)
        .where(
            CorrespondenceLink.target_id == incoming_id,
            CorrespondenceLink.relation == "REPLY_TO",
            reply.type == CorrespondenceType.OUTGOING,
            reply.created_by.is_distinct_from(actor_id),
            reply.confidentiality.in_(visible_levels),
            level_rank(reply.confidentiality) >= level_rank(incoming.confidentiality),
            reply.status.in_((IncomingStatus.DISPATCHED, IncomingStatus.CLOSED)),
            OutgoingDetails.origin == OutgoingOrigin.REPLY,
            OutgoingDetails.official_number.is_not(None),
            dispatched,
        )
        .correlate(Correspondence)
    )
