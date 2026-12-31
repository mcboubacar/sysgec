import { getAccessToken } from "../../../../lib/session";

export async function GET(request: Request, { params }: { params: Promise<{ id: string }> }) {
  const token = await getAccessToken();
  if (!token) return new Response("Connexion requise.", { status: 401 });

  const { id } = await params;
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  const response = await fetch(`${api}/api/v1/documents/${encodeURIComponent(id)}/content`, {
    headers: { Authorization: `Bearer ${token}` },
    cache: "no-store",
  }).catch(() => null);
  if (!response?.ok) {
    return new Response("Le document est indisponible ou votre accès est refusé.", {
      status: response?.status ?? 503,
      headers: { "Cache-Control": "private, no-store" },
    });
  }

  const mimeType = response.headers.get("Content-Type") ?? "application/octet-stream";
  const download = new URL(request.url).searchParams.has("download");
  const extension = mimeType.startsWith("application/pdf") ? ".pdf" : "";
  return new Response(response.body, {
    headers: {
      "Content-Type": mimeType,
      "Content-Disposition": `${download || !extension ? "attachment" : "inline"}; filename="courrier${extension}"`,
      "Cache-Control": "private, no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
