export const NOTIFICATIONS_PAGE_SIZE = 20;

export function notificationPage(value: unknown): number {
  const page = typeof value === "string" && /^\d+$/.test(value) ? Number(value) : 1;
  return page >= 1 && page <= Math.floor(2_147_483_647 / NOTIFICATIONS_PAGE_SIZE) ? page : 1;
}

export function notificationListUrl(page: number, unreadOnly: boolean, error?: "inaccessible" | "indisponible", locale: "fr" | "ar" = "fr"): string {
  const query = new URLSearchParams();
  if (locale === "ar") query.set("lang", "ar");
  if (unreadOnly) query.set("unread_only", "true");
  if (page > 1) query.set("page", String(page));
  if (error) query.set("lecture", error);
  return query.size ? `/notifications?${query}` : "/notifications";
}
