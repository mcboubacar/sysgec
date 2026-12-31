"""Habilitations de confidentialité effectives, sans attribution implicite."""

from sqlalchemy import ColumnElement, case

from app.models import ConfidentialityLevel, Correspondence, RoleCode
from app.schemas import UserContext

LEVELS = (
    ConfidentialityLevel.NORMAL,
    ConfidentialityLevel.RESTRICTED,
    ConfidentialityLevel.CONFIDENTIAL,
    ConfidentialityLevel.HIGHLY_CONFIDENTIAL,
)
CLEARANCES = (
    RoleCode.CLEARANCE_RESTRICTED,
    RoleCode.CLEARANCE_CONFIDENTIAL,
    RoleCode.CLEARANCE_HIGHLY_CONFIDENTIAL,
)


def clearance_rank(user: UserContext) -> int:
    """Le rôle de niveau le plus élevé couvre les niveaux inférieurs."""
    return max((index for index, role in enumerate(CLEARANCES, 1) if role in user.roles), default=0)


def has_clearance(user: UserContext, level: ConfidentialityLevel) -> bool:
    return LEVELS.index(level) <= clearance_rank(user)


def clearance_scope(user: UserContext) -> ColumnElement[bool]:
    return Correspondence.confidentiality.in_(LEVELS[: clearance_rank(user) + 1])


def qualifying_clearance_roles(level: ConfidentialityLevel) -> tuple[RoleCode, ...]:
    rank = LEVELS.index(level)
    return CLEARANCES[rank - 1 :] if rank else ()


def level_rank(column: ColumnElement[ConfidentialityLevel]) -> ColumnElement[int]:
    return case(*[(column == level, rank) for rank, level in enumerate(LEVELS)], else_=-1)
