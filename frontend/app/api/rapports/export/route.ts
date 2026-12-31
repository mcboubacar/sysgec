import { getAccessToken } from "../../../../lib/session";

export async function GET(request: Request) {
  const token = await getAccessToken();
  if (!token) return new Response("Connexion requise.", { status: 401 });
  const incoming = new URL(request.url).searchParams;
  const format = incoming.get("format");
  if (format !== "csv" && format !== "xlsx") return new Response("Format invalide.", { status: 400 });
  const query = new URLSearchParams({ format });
  for (const [field, param] of [["debut", "period_start"], ["fin", "period_end"]] as const) {
    const value = incoming.get(field);
    if (value) {
      if (!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number.isNaN(Date.parse(value))) return new Response("Date invalide.", { status: 400 });
      query.set(param, `${value}T${field === "debut" ? "00:00:00" : "23:59:59.999"}Z`);
    }
  }
  if (incoming.get("debut") && incoming.get("fin") && incoming.get("debut")! > incoming.get("fin")!) {
    return new Response("Période inversée.", { status: 400 });
  }
  const unit = incoming.get("unite");
  if (unit) {
    if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(unit)) return new Response("Entité invalide.", { status: 400 });
    query.set("unit_id", unit);
  }
  const api = process.env.SYSGEC_INTERNAL_API_URL ?? "http://backend:8000";
  try {
    const response = await fetch(`${api}/api/v1/reports/correspondences/export?${query}`, {
      headers: { Authorization: `Bearer ${token}` }, cache: "no-store",
    });
    if (!response.ok) return new Response("Export indisponible ou non autorisé.", { status: response.status });
    return new Response(response.body, { headers: {
      "Content-Type": format === "csv" ? "text/csv; charset=utf-8" : "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
      "Content-Disposition": `attachment; filename="sysgec-correspondances.${format}"`,
      "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
    } });
  } catch {
    return new Response("Export indisponible.", { status: 503 });
  }
}
