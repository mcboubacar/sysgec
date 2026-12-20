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
  row_version?: number;
  linked_reply_numbers?: string[];
};

export type IncomingResult =
  | { state: "unauthenticated"; items: [] }
  | { state: "ready"; items: IncomingCorrespondence[] }
  | { state: "error"; items: []; message: string };

const API_URL = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
export type Unit = { id: string; name: string; parent_id: string | null };
export const getUnits = (token?: string) => getJson<Unit[]>("/api/v1/organization/units", token);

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
};

export type CurrentUser = {
  organizational_unit_id: string;
  user_id: string;
  subject: string;
  email: string;
  display_name: string;
  roles: string[];
  unit_ids: string[];
};

type ApiResult<T> = { state: "unauthenticated" | "error"; data: null; message?: string } | { state: "ready"; data: T };

async function getJson<T>(path: string, token?: string): Promise<ApiResult<T>> {
  if (!token) return { state: "unauthenticated", data: null };
  try {
    const response = await fetch(`${API_URL}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (response.status === 401 || response.status === 403) return { state: "unauthenticated", data: null };
    if (!response.ok) return { state: "error", data: null, message: `Le service est indisponible (${response.status}).` };
    return { state: "ready", data: (await response.json()) as T };
  } catch {
    return { state: "error", data: null, message: "Le backend ne répond pas. Réessayez dans un instant." };
  }
}

export async function getIncoming(token?: string): Promise<IncomingResult> {
  const result = await getJson<IncomingCorrespondence[]>("/api/v1/incoming?offset=0&limit=50", token);
  if (result.state === "ready") return { state: "ready", items: result.data };
  if (result.state === "unauthenticated") return { state: "unauthenticated", items: [] };
  return { state: "error", items: [], message: result.message ?? "Le registre est indisponible." };
}

export const getDashboard = (token?: string) => getJson<DashboardSummary>("/api/v1/dashboard", token);
export const getNotifications = (token?: string) => getJson<Notification[]>("/api/v1/notifications?unread_only=false", token);
export const getArchive = (token?: string) => getJson<ArchiveRecord[]>("/api/v1/archive", token);
export const getOutgoing = (token?: string) => getJson<OutgoingCorrespondence[]>("/api/v1/outgoing?offset=0&limit=50", token);
export const getCorrespondence = (id: string, token?: string) => getJson<IncomingCorrespondence>(`/api/v1/correspondences/${encodeURIComponent(id)}`, token);
export const searchCorrespondences = (query: string, token?: string) => getJson<SearchResult[]>(`/api/v1/search?q=${encodeURIComponent(query)}&offset=0&limit=50`, token);
export const getCurrentUser = (token?: string) => getJson<CurrentUser>("/api/v1/me", token);
