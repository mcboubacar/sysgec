export type IncomingCorrespondence = {
  id: string;
  reference: string;
  subject: string;
  summary: string | null;
  received_at: string;
  priority: string;
  confidentiality: string;
  status: string;
  responsible_unit_id: string | null;
  type?: string;
  registered_at?: string;
  due_at?: string | null;
  closure_reason?: string | null;
  archive_status?: string;
  scan_archived_at?: string | null;
  scan_document_id?: string | null;
  row_version?: number;
  linked_reply_numbers?: string[];
  closing_reply_numbers?: string[];
  can_handle?: boolean;
  needs_routing_repair?: boolean;
  can_read_contributions?: boolean;
  can_create_reply?: boolean;
  sender: { contact: { name: string; organization: string | null; email: string | null } };
};

export type IncomingResult =
  | { state: "unauthenticated"; items: [] }
  | { state: "forbidden"; items: [] }
  | { state: "ready"; items: IncomingCorrespondence[] }
  | { state: "error"; items: []; message: string };

const API_URL = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
export type Unit = { id: string; name: string; code: string; parent_id: string | null; level: number };
export const getUnits = (token?: string) => getJson<Unit[]>("/api/v1/organization/units", token);
export type DirectoryContact = { id: string; name: string; organization: string | null; email: string | null; phone: string | null };
export const getDirectoryContacts = (token?: string, q = "", offset = 0) =>
  getJson<DirectoryContact[]>(`/api/v1/directory/contacts?q=${encodeURIComponent(q)}&offset=${offset}`, token);
export const getDirectoryContact = (id: string, token?: string) =>
  getJson<DirectoryContact>(`/api/v1/directory/contacts/${encodeURIComponent(id)}`, token);
export const saveDirectoryContact = (token: string, contact: Omit<DirectoryContact, "id">, id?: string) =>
  fetch(`${API_URL}/api/v1/directory/contacts${id ? `/${encodeURIComponent(id)}` : ""}`, {
    method: id ? "PUT" : "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify(contact),
    cache: "no-store",
  });
export type AssignableUser = { id: string; display_name: string; organizational_unit_id: string };
export const getEligibleAssignees = (id: string, unitId: string, token?: string) =>
  getJson<AssignableUser[]>(`/api/v1/correspondences/${encodeURIComponent(id)}/eligible-assignees?unit_id=${encodeURIComponent(unitId)}`, token);

export type DashboardSummary = {
  received: number;
  sent: number;
  to_route: number;
  in_progress: number;
  to_approve: number;
  to_sign: number;
  to_dispatch: number;
  overdue: number;
  closed_with_reply: number;
  closed_without_reply: number;
  average_processing_days: number | null;
  average_dispatch_days: number | null;
  on_time_rate: number | null;
  by_unit: Array<{
    unit_id: string | null;
    unit_name: string;
    received: number;
    sent: number;
    open: number;
    overdue: number;
  }>;
};

export type Notification = {
  id: string;
  correspondence_id: string | null;
  title: string;
  message: string;
  notification_type: string;
  read_at: string | null;
  created_at: string;
};

export type ArchiveRecord = {
  correspondence_id: string;
  reference: string;
  subject: string;
  summary: string | null;
  status: string;
  final_document_id: string | null;
  can_add_final_scan: boolean;
  links: { correspondence_id: string; reference: string; label: string }[];
  archived_at: string;
  retention_rule: string;
  physical_location: string | null;
  reopened_at: string | null;
};

export type OutgoingCorrespondence = {
  created_by: string | null;
  confidentiality: string;
  current_document_id: string | null;
  current_version_number: number;
  content_text: string | null;
  id: string;
  reference: string;
  official_number: string | null;
  subject: string;
  summary: string | null;
  status: string;
  origin: string;
  archive_status: string;
  row_version: number;
};

export type SearchResult = {
  correspondence_id: string;
  correspondence_type: string;
  reference: string;
  subject: string;
  status: string;
  snippet: string | null;
  snippet_source: "metadata" | "document";
};

export type CurrentUser = {
  can_create_outgoing: boolean;
  organizational_unit_id: string;
  user_id: string;
  subject: string;
  email: string;
  display_name: string;
  roles: string[];
  unit_ids: string[];
  access: {
    incoming: boolean;
    tasks: boolean;
    outgoing: boolean;
    archives: boolean;
    search: boolean;
    organization: boolean;
    identities: boolean;
    audit: boolean;
  };
};

type ApiResult<T> = { state: "unauthenticated" | "error"; data: null; message?: string; status?: number } | { state: "ready"; data: T };

async function getJson<T>(path: string, token?: string): Promise<ApiResult<T>> {
  if (!token) return { state: "unauthenticated", data: null };
  try {
    const response = await fetch(`${API_URL}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (response.status === 401 || response.status === 403) return { state: "unauthenticated", data: null, status: response.status };
    if (!response.ok) return { state: "error", data: null, status: response.status, message: `Le service est indisponible (${response.status}).` };
    return { state: "ready", data: (await response.json()) as T };
  } catch {
    return { state: "error", data: null, message: "Le backend ne répond pas. Réessayez dans un instant." };
  }
}

export async function getIncoming(token?: string, offset = 0, limit = 50, filters: Record<string, string> = {}): Promise<IncomingResult> {
  const query = new URLSearchParams({ ...filters, offset: String(offset), limit: String(limit) });
  const result = await getJson<IncomingCorrespondence[]>(`/api/v1/incoming?${query}`, token);
  if (result.state === "ready") return { state: "ready", items: result.data };
  if (result.state === "unauthenticated" && result.status === 403) return { state: "forbidden", items: [] };
  if (result.state === "unauthenticated") return { state: "unauthenticated", items: [] };
  return { state: "error", items: [], message: result.message ?? "Le registre est indisponible." };
}

export const getDashboard = (token?: string, filters: Record<string, string> = {}) =>
  getJson<DashboardSummary>(`/api/v1/dashboard?${new URLSearchParams(filters)}`, token);
export const getUnreadCount = (token?: string) => getJson<number>("/api/v1/notifications/unread-count", token);
export const getNotifications = (token?: string, unreadOnly = false, offset = 0, limit = 50) =>
  getJson<Notification[]>(`/api/v1/notifications?unread_only=${unreadOnly}&offset=${offset}&limit=${limit}`, token);

export const markNotificationRead = (id: string, token: string) =>
  fetch(`${API_URL}/api/v1/notifications/${encodeURIComponent(id)}/read`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
export const getArchive = (token?: string, offset = 0, limit = 50, filters: Record<string, string> = {}) =>
  getJson<ArchiveRecord[]>(`/api/v1/archive?${new URLSearchParams({ ...filters, offset: String(offset), limit: String(limit) })}`, token);
export const getCorrespondenceKeywords = (id: string, token?: string) =>
  getJson<string[]>(`/api/v1/correspondences/${encodeURIComponent(id)}/keywords`, token);
export const getOutgoing = (token?: string, offset = 0, limit = 50, signatureOnly = false, correspondenceId?: string, filters: Record<string, string> = {}) =>
  getJson<OutgoingCorrespondence[]>(
    `/api/v1/outgoing?offset=${offset}&limit=${limit}&signature_only=${signatureOnly}${correspondenceId ? `&correspondence_id=${encodeURIComponent(correspondenceId)}` : ""}&${new URLSearchParams(filters)}`,
    token,
  );
export const getCorrespondence = (id: string, token?: string) => getJson<IncomingCorrespondence>(`/api/v1/correspondences/${encodeURIComponent(id)}`, token);
export type DocumentStatus = { id: string; ocr_status: "NOT_REQUESTED" | "QUEUED" | "PROCESSING" | "COMPLETED" | "FAILED"; security_status: "PENDING" | "CLEAN" | "QUARANTINED" | "REJECTED" };
export const getDocumentStatus = (id: string, token?: string) =>
  getJson<DocumentStatus>(`/api/v1/documents/${encodeURIComponent(id)}/status`, token);
export type CorrespondenceDocument = {
  id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  security_status: DocumentStatus["security_status"];
  ocr_status: DocumentStatus["ocr_status"];
  created_at: string;
};
export const getCorrespondenceDocuments = (id: string, token: string | undefined, offset: number, limit: number, excludeId?: string) => {
  const query = new URLSearchParams({ offset: String(offset), limit: String(limit) });
  if (excludeId) query.set("exclude_id", excludeId);
  return getJson<CorrespondenceDocument[]>(`/api/v1/correspondences/${encodeURIComponent(id)}/documents?${query}`, token);
};

export type WorkflowEvent = {
  id: string;
  action: string;
  destination: string | null;
  previous_status: string | null;
  new_status: string | null;
  created_at: string;
};

export const getCorrespondenceHistory = (id: string, token: string | undefined, offset: number, limit: number) =>
  getJson<WorkflowEvent[]>(`/api/v1/correspondences/${encodeURIComponent(id)}/history?offset=${offset}&limit=${limit}`, token);

export type MyTask = {
  assignment_id: string | null;
  correspondence_id: string;
  correspondence_type: "INCOMING" | "OUTGOING";
  reference: string;
  subject: string;
  kind: "RESPONSIBLE" | "CONTRIBUTION" | "SCAN" | "SUBMIT_ROUTING" | "ROUTING" | "DRAFTING" |
    "APPROVAL" | "REQUEST_SIGNATURE" | "SIGNATURE" | "REGISTRATION" | "DISPATCH" | "CLOSURE" | "CLOSE_WITH_REPLY" | "ARCHIVAL";
  status: string;
  priority: "NORMAL" | "HIGH" | "URGENT";
  assigned_at: string;
  due_at: string | null;
};

export const getMyTasks = (token: string | undefined, offset: number, limit: number) =>
  getJson<MyTask[]>(`/api/v1/tasks/me?offset=${offset}&limit=${limit}`, token);

export type TaskHistoryEntry = {
  id: string;
  created_at: string;
  correspondence_id: string | null;
  correspondence_type: "INCOMING" | "OUTGOING";
  reference: string | null;
  action: string;
  destination: string | null;
  status: string | null;
};

export function getMyTaskHistory(
  token: string | undefined,
  offset: number,
  limit: number,
  filters: Partial<Record<"date_from" | "date_to" | "reference" | "action" | "destination", string>>,
) {
  const query = new URLSearchParams({ offset: String(offset), limit: String(limit) });
  for (const [name, value] of Object.entries(filters)) {
    if (value) query.set(name, value);
  }
  return getJson<TaskHistoryEntry[]>(`/api/v1/tasks/me/history?${query}`, token);
}

type ContributionDetail = {
  reference: string;
  subject: string;
  request_text: string;
  due_at: string | null;
  row_version: number;
};

export const getContribution = (id: string, token?: string) =>
  getJson<ContributionDetail>(`/api/v1/correspondences/${encodeURIComponent(id)}/contribution`, token);

type ContributionResponse = {
  id: string;
  unit_name: string;
  response_text: string;
  completed_at: string | null;
};

export const getContributionResponses = (id: string, token: string | undefined, offset: number, limit: number) =>
  getJson<ContributionResponse[]>(`/api/v1/correspondences/${encodeURIComponent(id)}/contribution-responses?offset=${offset}&limit=${limit}`, token);
export type SearchMode = "all" | "metadata" | "documents";
export const searchCorrespondences = (token: string | undefined, filters: Record<string, string>) =>
  getJson<SearchResult[]>(`/api/v1/search?${new URLSearchParams(filters)}`, token);
export const getCurrentUser = (token?: string) => getJson<CurrentUser>("/api/v1/me", token);

export const getRoleScopes = (token?: string, offset = 0) =>
  getJson<Array<{ id: string; display_name: string; role: string; unit_name: string | null }>>(
    `/api/v1/admin/role-scopes?offset=${offset}&limit=21`, token,
  );

export const getAuditEntries = (token?: string, offset = 0) =>
  getJson<Array<{ id: string; action: string; resource_type: string; actor_user_id: string | null; created_at: string }>>(
    `/api/v1/admin/audit?offset=${offset}&limit=21`, token,
  );

export const createOrganizationUnit = (token: string, unit: { name: string; code: string; parent_id: string | null }) =>
  fetch(`${API_URL}/api/v1/organization/units`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
    body: JSON.stringify(unit),
  });
