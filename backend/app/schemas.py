import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import (
    ConfidentialityLevel,
    CorrespondenceType,
    DocumentSecurityStatus,
    IncomingStatus,
    OcrStatus,
    OutgoingOrigin,
    OutgoingStatus,
    Priority,
    RoleCode,
)


class UserContext(BaseModel):
    subject: str
    email: str | None = None
    display_name: str | None = None
    roles: list[RoleCode] = Field(default_factory=list)
    unit_ids: list[uuid.UUID] = Field(default_factory=list)


class MeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    user_id: uuid.UUID
    subject: str
    email: str
    display_name: str
    organizational_unit_id: uuid.UUID
    job_function: str
    roles: list[RoleCode]
    unit_ids: list[uuid.UUID]


class OrganizationalUnitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str = Field(pattern=r"^[A-Z0-9_-]{2,50}$")
    parent_id: uuid.UUID | None = None


class OrganizationalUnitResponse(OrganizationalUnitCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool
    level: int


class ContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    organization: str | None = Field(default=None, max_length=300)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=50)


class IncomingCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=10000)
    letter_date: datetime | None = None
    received_at: datetime
    external_reference: str | None = Field(default=None, max_length=200)
    channel: str | None = Field(default=None, max_length=50)
    priority: Priority = Priority.NORMAL
    confidentiality: ConfidentialityLevel = ConfidentialityLevel.NORMAL
    sender: ContactInput
    recipients: list[ContactInput] = Field(default_factory=list, max_length=50)


class PartyResponse(BaseModel):
    role: str
    contact: ContactInput


class IncomingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    type: CorrespondenceType
    reference: str
    subject: str
    summary: str | None
    letter_date: datetime | None
    registered_at: datetime
    received_at: datetime
    external_reference: str | None
    channel: str | None
    priority: Priority
    confidentiality: ConfidentialityLevel
    status: IncomingStatus
    archive_status: str
    responsible_unit_id: uuid.UUID | None
    due_at: datetime | None
    closure_reason: str | None
    row_version: int
    scanned_at: datetime | None = None
    scan_archived_at: datetime | None = None
    scan_document_id: uuid.UUID | None = None
    linked_reply_numbers: list[str] = Field(default_factory=list)
    sender: PartyResponse
    recipients: list[PartyResponse]


class TransitionCommand(BaseModel):
    expected_row_version: int = Field(ge=1)


class AssignCommand(TransitionCommand):
    organizational_unit_id: uuid.UUID
    assigned_user_id: uuid.UUID | None = None
    due_at: datetime | None = None
    purpose: str = Field(default="ACTION", pattern="^(INFORMATION|ACTION)$")


class CopyAssignmentCommand(BaseModel):
    organizational_unit_id: uuid.UUID
    assigned_user_id: uuid.UUID | None = None
    due_at: datetime | None = None
    purpose: str = Field(default="INFORMATION", pattern="^(INFORMATION|ACTION)$")


class IncomingScanArchiveCommand(BaseModel):
    document_id: uuid.UUID


class InstructionCreate(BaseModel):
    text: str = Field(min_length=1, max_length=10000)
    due_at: datetime | None = None
    assignment_id: uuid.UUID | None = None


class ContributionCreate(TransitionCommand):
    target_unit_id: uuid.UUID
    request_text: str = Field(min_length=1, max_length=10000)
    due_at: datetime | None = None


class ContributionComplete(TransitionCommand):
    response_text: str = Field(min_length=1, max_length=20000)


class CloseWithoutReplyCommand(TransitionCommand):
    reason: str = Field(min_length=1, max_length=2000)


class ReplyNumberCommand(TransitionCommand):
    official_number: str = Field(min_length=1, max_length=100)


class OutgoingCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=10000)
    letter_date: datetime | None = None
    origin: OutgoingOrigin = OutgoingOrigin.SPONTANEOUS
    draft_text: str = Field(min_length=1, max_length=100000)
    recipients: list[ContactInput] = Field(min_length=1, max_length=50)
    copies: list[ContactInput] = Field(default_factory=list, max_length=50)
    reply_to_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class OutgoingResponse(BaseModel):
    archive_status: str
    content_text: str | None = None
    id: uuid.UUID
    type: CorrespondenceType
    reference: str
    official_number: str | None
    subject: str
    summary: str | None
    status: OutgoingStatus
    origin: OutgoingOrigin
    row_version: int
    current_version_id: uuid.UUID
    current_version_number: int
    current_version_locked: bool


class OutgoingTransition(TransitionCommand):
    comment: str | None = Field(default=None, max_length=5000)


class OutgoingVersionCreate(BaseModel):
    content_text: str = Field(min_length=1, max_length=100000)


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    correspondence_id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    security_status: DocumentSecurityStatus
    ocr_status: OcrStatus
    extracted_text: str | None


class SearchResult(BaseModel):
    correspondence_id: uuid.UUID
    correspondence_type: CorrespondenceType
    reference: str
    subject: str
    status: str
    snippet: str | None


class ArchiveCommand(BaseModel):
    retention_rule: str = Field(min_length=1, max_length=200)
    physical_location: str | None = Field(default=None, max_length=300)
    final_document_id: uuid.UUID | None = None


class ReopenCommand(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class ArchiveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    correspondence_id: uuid.UUID
    archived_at: datetime
    retention_rule: str
    physical_location: str | None
    reopened_at: datetime | None
    reopened_reason: str | None


class ArchivedLink(BaseModel):
    correspondence_id: uuid.UUID
    reference: str
    label: str


class ArchiveListItem(ArchiveResponse):
    reference: str
    subject: str
    summary: str | None
    status: IncomingStatus
    final_document_id: uuid.UUID | None
    can_add_final_scan: bool
    links: list[ArchivedLink] = Field(default_factory=list)


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    correspondence_id: uuid.UUID | None
    notification_type: str
    title: str
    message: str
    read_at: datetime | None
    created_at: datetime


class DashboardUnitMetric(BaseModel):
    unit_id: uuid.UUID | None
    unit_name: str
    received: int
    sent: int
    open: int
    overdue: int


class DashboardSummary(BaseModel):
    period_start: datetime | None
    period_end: datetime | None
    received: int
    sent: int
    to_route: int
    in_progress: int
    to_approve: int
    to_sign: int
    to_dispatch: int
    closed_with_reply: int
    closed_without_reply: int
    overdue: int
    average_processing_days: float | None
    on_time_rate: float | None
    by_unit: list[DashboardUnitMetric]


class SignOutgoing(TransitionCommand):
    document_id: uuid.UUID
    mime_type: str = Field(default="application/pdf", max_length=100)


class DispatchOutgoing(TransitionCommand):
    proof_reference: str = Field(min_length=1, max_length=500)
    dispatched_at: datetime
