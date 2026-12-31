import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    CHAR,
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class UUIDType(TypeDecorator):
    impl = CHAR
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        return dialect.type_descriptor(CHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return value if dialect.name == "postgresql" else str(value)

    def process_result_value(self, value, dialect):
        return value if value is None or isinstance(value, uuid.UUID) else uuid.UUID(value)


class Base(DeclarativeBase):
    pass


class RoleCode(enum.StrEnum):
    MAIL_OFFICE = "MAIL_OFFICE"
    ROUTING_AUTHORITY = "ROUTING_AUTHORITY"
    UNIT_MANAGER = "UNIT_MANAGER"
    CASE_OFFICER = "CASE_OFFICER"
    APPROVER = "APPROVER"
    SIGNATORY = "SIGNATORY"
    ARCHIVE_READER = "ARCHIVE_READER"
    FUNCTIONAL_ADMIN = "FUNCTIONAL_ADMIN"
    SYSTEM_ADMIN = "SYSTEM_ADMIN"
    AUDITOR = "AUDITOR"
    CLEARANCE_RESTRICTED = "CLEARANCE_RESTRICTED"
    CLEARANCE_CONFIDENTIAL = "CLEARANCE_CONFIDENTIAL"
    CLEARANCE_HIGHLY_CONFIDENTIAL = "CLEARANCE_HIGHLY_CONFIDENTIAL"


class CorrespondenceType(enum.StrEnum):
    INCOMING = "INCOMING"
    OUTGOING = "OUTGOING"


class IncomingStatus(enum.StrEnum):
    REGISTERED = "REGISTERED"
    PENDING_ROUTING = "PENDING_ROUTING"
    ASSIGNED = "ASSIGNED"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_CONTRIBUTION = "PENDING_CONTRIBUTION"
    PENDING_REPLY = "PENDING_REPLY"
    CLOSED_WITHOUT_REPLY = "CLOSED_WITHOUT_REPLY"
    CLOSED_WITH_REPLY = "CLOSED_WITH_REPLY"
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    RETURNED = "RETURNED"
    APPROVED = "APPROVED"
    PENDING_SIGNATURE = "PENDING_SIGNATURE"
    SIGNED = "SIGNED"
    DISPATCHED = "DISPATCHED"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


OutgoingStatus = IncomingStatus


class Priority(enum.StrEnum):
    NORMAL = "NORMAL"
    URGENT = "URGENT"
    HIGH = "HIGH"


class ConfidentialityLevel(enum.StrEnum):
    NORMAL = "NORMAL"
    RESTRICTED = "RESTRICTED"
    CONFIDENTIAL = "CONFIDENTIAL"
    HIGHLY_CONFIDENTIAL = "HIGHLY_CONFIDENTIAL"


class AssignmentKind(enum.StrEnum):
    RESPONSIBLE = "RESPONSIBLE"
    COPY = "COPY"
    CONTRIBUTION = "CONTRIBUTION"


class AssignmentPurpose(enum.StrEnum):
    INFORMATION = "INFORMATION"
    ACTION = "ACTION"


class AssignmentStatus(enum.StrEnum):
    ACTIVE = "ACTIVE"
    ENDED = "ENDED"
    COMPLETED = "COMPLETED"


class ContributionStatus(enum.StrEnum):
    REQUESTED = "REQUESTED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class OutgoingOrigin(enum.StrEnum):
    SPONTANEOUS = "SPONTANEOUS"
    REPLY = "REPLY"


class ApprovalStatus(enum.StrEnum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


class DocumentVersionKind(enum.StrEnum):
    DRAFT = "DRAFT"
    SIGNED = "SIGNED"


class SignatureMode(enum.StrEnum):
    MANUSCRIPT_DEPOSIT = "MANUSCRIPT_DEPOSIT"


class DocumentSecurityStatus(enum.StrEnum):
    PENDING = "PENDING"
    CLEAN = "CLEAN"
    QUARANTINED = "QUARANTINED"
    REJECTED = "REJECTED"


class OcrStatus(enum.StrEnum):
    NOT_REQUESTED = "NOT_REQUESTED"
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class OrganizationalUnit(Base):
    __tablename__ = "organizational_units"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("organizational_units.id"))
    level: Mapped[int] = mapped_column(nullable=False, default=1)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    parent: Mapped["OrganizationalUnit | None"] = relationship(remote_side=[id])


class User(Base):
    __tablename__ = "users"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    oidc_subject: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)
    organizational_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizational_units.id"), nullable=False
    )
    job_function: Mapped[str] = mapped_column(String(200), nullable=False, default="À définir")
    oidc_unit_iat: Mapped[int | None] = mapped_column(BigInteger)
    oidc_roles_iat: Mapped[int | None] = mapped_column(BigInteger)
    keycloak_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    keycloak_disabled_at: Mapped[int | None] = mapped_column(BigInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Role(Base):
    __tablename__ = "roles"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    code: Mapped[RoleCode] = mapped_column(Enum(RoleCode), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)


class UserRoleScope(Base):
    __tablename__ = "user_role_scopes"
    __table_args__ = (UniqueConstraint("user_id", "role_id", "organizational_unit_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"), nullable=False)
    organizational_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizational_units.id")
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(100), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(String(100))
    metadata_json: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Correspondence(Base):
    __tablename__ = "correspondences"
    __table_args__ = (UniqueConstraint("reference"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    type: Mapped[CorrespondenceType] = mapped_column(Enum(CorrespondenceType), nullable=False)
    reference: Mapped[str] = mapped_column(String(100), nullable=False)
    subject: Mapped[str] = mapped_column(String(500), nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    letter_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    registered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    priority: Mapped[Priority] = mapped_column(
        Enum(Priority), nullable=False, default=Priority.NORMAL
    )
    confidentiality: Mapped[ConfidentialityLevel] = mapped_column(
        Enum(ConfidentialityLevel), nullable=False, default=ConfidentialityLevel.NORMAL
    )
    status: Mapped[IncomingStatus] = mapped_column(
        Enum(IncomingStatus, name="incomingstatus"),
        nullable=False,
        default=IncomingStatus.REGISTERED,
    )
    responsible_unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("organizational_units.id")
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archive_status: Mapped[str] = mapped_column(String(30), nullable=False, default="ACTIVE")
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closure_reason: Mapped[str | None] = mapped_column(Text)
    row_version: Mapped[int] = mapped_column(nullable=False, default=1)


class IncomingDetails(Base):
    __tablename__ = "incoming_details"
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), primary_key=True
    )
    external_reference: Mapped[str | None] = mapped_column(String(200))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    channel: Mapped[str | None] = mapped_column(String(50))
    scan_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id"))
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scan_archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Contact(Base):
    __tablename__ = "contacts"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(300))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))


class DirectoryContact(Base):
    """Contact partagé explicitement, distinct des parties historiques des courriers."""

    __tablename__ = "directory_contacts"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    organization: Mapped[str | None] = mapped_column(String(300))
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CorrespondenceParty(Base):
    __tablename__ = "correspondence_parties"
    __table_args__ = (UniqueConstraint("correspondence_id", "contact_id", "role"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    contact_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contacts.id"), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False)


class Keyword(Base):
    __tablename__ = "keywords"
    __table_args__ = (UniqueConstraint("normalized_label", name="uq_keywords_normalized_label"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    label: Mapped[str] = mapped_column(String(100), nullable=False)
    normalized_label: Mapped[str] = mapped_column(String(100), nullable=False)


class CorrespondenceKeyword(Base):
    __tablename__ = "correspondence_keywords"
    __table_args__ = (Index("ix_correspondence_keywords_keyword_id", "keyword_id"),)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), primary_key=True
    )
    keyword_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("keywords.id"), primary_key=True)


class WorkflowEvent(Base):
    __tablename__ = "workflow_events"
    __table_args__ = (Index("ix_workflow_events_actor_time", "actor_user_id", "created_at", "id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(100), nullable=False)
    destination: Mapped[str | None] = mapped_column(Text)
    previous_status: Mapped[str | None] = mapped_column(String(50))
    new_status: Mapped[str | None] = mapped_column(String(50))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    organizational_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizational_units.id"), nullable=False
    )
    assigned_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    kind: Mapped[AssignmentKind] = mapped_column(Enum(AssignmentKind), nullable=False)
    purpose: Mapped[AssignmentPurpose] = mapped_column(
        Enum(AssignmentPurpose), nullable=False, default=AssignmentPurpose.ACTION
    )
    status: Mapped[AssignmentStatus] = mapped_column(
        Enum(AssignmentStatus), nullable=False, default=AssignmentStatus.ACTIVE
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Instruction(Base):
    __tablename__ = "instructions"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("assignments.id"))
    text: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ContributionRequest(Base):
    __tablename__ = "contribution_requests"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    target_unit_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("organizational_units.id"), nullable=False
    )
    request_text: Mapped[str] = mapped_column(Text, nullable=False)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[ContributionStatus] = mapped_column(
        Enum(ContributionStatus), nullable=False, default=ContributionStatus.REQUESTED
    )
    response_text: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OutgoingDetails(Base):
    __tablename__ = "outgoing_details"
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), primary_key=True
    )
    origin: Mapped[OutgoingOrigin] = mapped_column(Enum(OutgoingOrigin), nullable=False)
    official_number: Mapped[str | None] = mapped_column(String(100), unique=True)
    reservation_reference: Mapped[str | None] = mapped_column(String(100), unique=True)


class CorrespondenceLink(Base):
    __tablename__ = "correspondence_links"
    __table_args__ = (UniqueConstraint("source_id", "target_id", "relation"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("correspondences.id"), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("correspondences.id"), nullable=False)
    relation: Mapped[str] = mapped_column(String(30), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocumentVersion(Base):
    __tablename__ = "document_versions"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id"))
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(nullable=False)
    kind: Mapped[DocumentVersionKind] = mapped_column(Enum(DocumentVersionKind), nullable=False)
    content_text: Mapped[str | None] = mapped_column(Text)
    storage_key: Mapped[str | None] = mapped_column(String(500))
    mime_type: Mapped[str | None] = mapped_column(String(100))
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scanned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    __table_args__ = (UniqueConstraint("correspondence_id", "version_number"),)


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    size_bytes: Mapped[int] = mapped_column(nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(500), unique=True, nullable=False)
    security_status: Mapped[DocumentSecurityStatus] = mapped_column(
        Enum(DocumentSecurityStatus), nullable=False, default=DocumentSecurityStatus.PENDING
    )
    ocr_status: Mapped[OcrStatus] = mapped_column(
        Enum(OcrStatus), nullable=False, default=OcrStatus.NOT_REQUESTED
    )
    ocr_attempts: Mapped[int] = mapped_column(default=0, server_default="0", nullable=False)
    ocr_lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extracted_text: Mapped[str | None] = mapped_column(Text)
    normalized_text: Mapped[str | None] = mapped_column(Text)
    failure_reason: Mapped[str | None] = mapped_column(String(500))
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    quarantined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ArchiveRecord(Base):
    __tablename__ = "archive_records"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), unique=True, nullable=False
    )
    archived_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    retention_rule: Mapped[str] = mapped_column(String(200), nullable=False)
    physical_location: Mapped[str | None] = mapped_column(String(300))
    final_document_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("documents.id"))
    reopened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reopened_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("dedupe_key"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    correspondence_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("correspondences.id"))
    notification_type: Mapped[str] = mapped_column(String(50), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(String(1000), nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(255), unique=True)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Approval(Base):
    __tablename__ = "approvals"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    document_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id"), nullable=False
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    status: Mapped[ApprovalStatus] = mapped_column(Enum(ApprovalStatus), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Signature(Base):
    __tablename__ = "signatures"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    document_version_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("document_versions.id"), nullable=False
    )
    signer_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    mode: Mapped[SignatureMode] = mapped_column(Enum(SignatureMode), nullable=False)
    signed_document_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Dispatch(Base):
    __tablename__ = "dispatches"
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    correspondence_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("correspondences.id"), nullable=False
    )
    proof_reference: Mapped[str] = mapped_column(String(500), nullable=False)
    dispatched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))


class NumberingSequence(Base):
    __tablename__ = "numbering_sequences"
    __table_args__ = (UniqueConstraint("prefix", "year"),)
    id: Mapped[uuid.UUID] = mapped_column(UUIDType, primary_key=True, default=uuid.uuid4)
    prefix: Mapped[str] = mapped_column(String(10), nullable=False)
    year: Mapped[int] = mapped_column(nullable=False)
    last_value: Mapped[int] = mapped_column(nullable=False, default=0)
