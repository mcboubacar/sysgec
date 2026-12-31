import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints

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


class NavigationAccess(BaseModel):
    incoming: bool
    tasks: bool
    outgoing: bool
    archives: bool
    search: bool
    organization: bool
    identities: bool
    audit: bool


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
    access: NavigationAccess
    can_create_outgoing: bool


class OrganizationalUnitCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str = Field(pattern=r"^[A-Z0-9_-]{2,50}$")
    parent_id: uuid.UUID | None = None


class OrganizationalUnitResponse(OrganizationalUnitCreate):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    is_active: bool
    level: int


class RoleScopeResponse(BaseModel):
    id: uuid.UUID
    display_name: str
    role: RoleCode
    unit_name: str | None


class AuditEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    action: str
    resource_type: str
    actor_user_id: uuid.UUID | None
    created_at: datetime


class ContactInput(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    organization: str | None = Field(default=None, max_length=300)
    email: str | None = Field(default=None, max_length=320)
    phone: str | None = Field(default=None, max_length=50)


class DirectoryContactResponse(ContactInput):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID


class IncomingCreate(BaseModel):
    subject: str = Field(min_length=1, max_length=500)
    summary: str | None = Field(default=None, max_length=10000)
    letter_date: datetime | None = None
    received_at: datetime
    external_reference: str | None = Field(default=None, max_length=200)
    channel: str | None = Field(default=None, max_length=50)
    priority: Priority = Priority.NORMAL
    confidentiality: ConfidentialityLevel = ConfidentialityLevel.NORMAL
    follow_up_to_id: uuid.UUID | None = None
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
    closing_reply_numbers: list[str] = Field(default_factory=list)
    can_handle: bool = False
    needs_routing_repair: bool = False
    can_read_contributions: bool = False
    can_create_reply: bool = False
    sender: PartyResponse
    recipients: list[PartyResponse]


class TransitionCommand(BaseModel):
    expected_row_version: int = Field(ge=1)


class WorkflowEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    actor_user_id: uuid.UUID | None
    action: str
    destination: str | None
    previous_status: str | None
    new_status: str | None
    created_at: datetime


class PersonalHistoryItem(BaseModel):
    id: uuid.UUID
    created_at: datetime
    correspondence_id: uuid.UUID | None
    correspondence_type: CorrespondenceType
    reference: str | None
    action: str
    destination: str | None
    status: str | None


class TaskResponse(BaseModel):
    assignment_id: uuid.UUID | None
    correspondence_id: uuid.UUID
    correspondence_type: CorrespondenceType
    reference: str
    subject: str
    kind: Literal[
        "RESPONSIBLE",
        "CONTRIBUTION",
        "SCAN",
        "SUBMIT_ROUTING",
        "ROUTING",
        "DRAFTING",
        "APPROVAL",
        "REQUEST_SIGNATURE",
        "SIGNATURE",
        "REGISTRATION",
        "DISPATCH",
        "CLOSURE",
        "CLOSE_WITH_REPLY",
        "ARCHIVAL",
    ]
    status: IncomingStatus
    priority: Priority
    assigned_at: datetime
    due_at: datetime | None


class AssignCommand(TransitionCommand):
    organizational_unit_id: uuid.UUID
    assigned_user_id: uuid.UUID | None = None
    due_at: datetime | None = None
    purpose: Literal["ACTION"] = "ACTION"


class AssignableUser(BaseModel):
    id: uuid.UUID
    display_name: str
    organizational_unit_id: uuid.UUID


class CopyAssignmentCommand(BaseModel):
    expected_row_version: int | None = Field(default=None, ge=1)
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
    request_text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)
    ]
    due_at: datetime | None = None


class ContributionComplete(TransitionCommand):
    response_text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=20000)
    ]


class ContributionDetail(BaseModel):
    reference: str
    subject: str
    request_text: str
    due_at: datetime | None
    row_version: int


class ContributionResponse(BaseModel):
    id: uuid.UUID
    unit_name: str
    response_text: str
    completed_at: datetime | None


class CloseWithoutReplyCommand(TransitionCommand):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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
    confidentiality: ConfidentialityLevel
    content_text: str | None = None
    id: uuid.UUID
    created_by: uuid.UUID | None
    type: CorrespondenceType
    reference: str
    official_number: str | None
    subject: str
    summary: str | None
    status: OutgoingStatus
    origin: OutgoingOrigin
    row_version: int
    current_version_id: uuid.UUID
    current_document_id: uuid.UUID | None = None
    current_version_number: int
    current_version_locked: bool


class OutgoingTransition(TransitionCommand):
    comment: str | None = Field(default=None, max_length=5000)


class OutgoingVersionCreate(TransitionCommand):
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


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    ocr_status: OcrStatus
    security_status: DocumentSecurityStatus


class DocumentListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    security_status: DocumentSecurityStatus
    ocr_status: OcrStatus
    created_at: datetime


class SearchResult(BaseModel):
    correspondence_id: uuid.UUID
    correspondence_type: CorrespondenceType
    reference: str
    subject: str
    status: str
    snippet: str | None
    snippet_source: Literal["metadata", "document"] = "metadata"


class KeywordUpdate(BaseModel):
    expected_row_version: int = Field(ge=1)
    keywords: list[
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    ] = Field(max_length=20)


class RelationCreate(BaseModel):
    expected_row_version: int = Field(ge=1)
    target_reference: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)
    ]
    relation: Literal["FOLLOW_UP_TO", "REMINDER_OF", "RELATED_TO"]


class RelatedCorrespondence(BaseModel):
    correspondence_id: uuid.UUID
    reference: str
    subject: str
    correspondence_type: CorrespondenceType
    relation: Literal["REPLY_TO", "FOLLOW_UP_TO", "REMINDER_OF", "RELATED_TO"]
    direction: Literal["source_to_target", "target_to_source"]
    archived: bool


class ArchiveCommand(BaseModel):
    missing_document_reason: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
        | None
    ) = None
    retention_rule: str = Field(min_length=1, max_length=200)
    physical_location: str | None = Field(default=None, max_length=300)
    final_document_id: uuid.UUID | None = None


class ReopenCommand(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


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
    average_dispatch_days: float | None
    on_time_rate: float | None
    by_unit: list[DashboardUnitMetric]


class SignOutgoing(TransitionCommand):
    document_id: uuid.UUID
    mime_type: str = Field(default="application/pdf", max_length=100)


class DispatchOutgoing(TransitionCommand):
    proof_reference: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)
    ]
    dispatched_at: AwareDatetime
