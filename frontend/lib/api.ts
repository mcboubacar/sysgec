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
};

export type IncomingResult =
  | { state: "unauthenticated"; items: [] }
  | { state: "ready"; items: IncomingCorrespondence[] }
  | { state: "error"; items: []; message: string };

const API_URL = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";

export async function getIncoming(token = process.env.SYSGEC_API_TOKEN): Promise<IncomingResult> {
  if (!token) return { state: "unauthenticated", items: [] };
  try {
    const response = await fetch(`${API_URL}/api/v1/incoming?offset=0&limit=50`, {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (response.status === 401 || response.status === 403) return { state: "unauthenticated", items: [] };
    if (!response.ok) return { state: "error", items: [], message: `Le registre est indisponible (${response.status}).` };
    return { state: "ready", items: (await response.json()) as IncomingCorrespondence[] };
  } catch {
    return { state: "error", items: [], message: "Le backend ne répond pas. Réessayez dans un instant." };
  }
}
