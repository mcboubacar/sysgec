import { getAccessToken } from "../../../../../lib/session";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const token = await getAccessToken();
  if (!token) return new Response("Connexion requise.", { status: 401 });

  const { id } = await params;
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(
    `${api}/api/v1/outgoing?correspondence_id=${encodeURIComponent(id)}&limit=1`,
    { headers: { Authorization: `Bearer ${token}` }, cache: "no-store" },
  ).catch(() => null);
  if (!response?.ok) {
    return new Response("Le courrier est indisponible ou votre accès est refusé.", {
      status: response?.status ?? 503,
      headers: { "Cache-Control": "private, no-store" },
    });
  }
  const rows = await response.json() as Array<{ id: string; content_text: string | null }>;
  const content = rows.find((row) => row.id === id)?.content_text;
  if (!content) return new Response("Aucun texte disponible pour ce courrier.", { status: 404 });
  const download = new URL(request.url).searchParams.has("download");
  return new Response(content, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
      "Content-Disposition": `${download ? "attachment" : "inline"}; filename="courrier.txt"`,
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
      "Content-Security-Policy": "default-src 'none'; sandbox",
    },
  });
}
