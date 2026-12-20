import { getAccessToken } from "../../../../../lib/session";

export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const token = await getAccessToken();
  if (!token) return new Response("Connexion requise.", { status: 401 });

  const { id } = await params;
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(`${api}/api/v1/archive/${encodeURIComponent(id)}/document`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  });
  if (!response.ok) {
    return new Response("Le document final est indisponible.", { status: response.status });
  }
  return new Response(response.body, {
    headers: {
      "Content-Type": response.headers.get("Content-Type") ?? "application/octet-stream",
      "Content-Disposition": "attachment",
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
