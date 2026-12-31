"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { getNotifications, markNotificationRead } from "../../lib/api";
import { getAccessToken } from "../../lib/session";
import { NOTIFICATIONS_PAGE_SIZE, notificationListUrl, notificationPage } from "./list-state";

export async function markRead(formData: FormData) {
  const locale = formData.get("lang") === "ar" ? "ar" : "fr";
  const unreadOnly = formData.get("unread_only") === "true";
  const page = notificationPage(formData.get("page"));
  const returnTo = notificationListUrl(page, unreadOnly, undefined, locale);
  const loginUrl = `/api/auth/login?returnTo=${encodeURIComponent(returnTo)}`;
  const errorUrl = (error: "inaccessible" | "indisponible") =>
    notificationListUrl(page, unreadOnly, error, locale);
  const token = await getAccessToken();
  if (!token) redirect(loginUrl);
  const id = formData.get("notification_id");
  if (typeof id !== "string" || !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id)) {
    redirect(errorUrl("inaccessible"));
  }

  const response = await markNotificationRead(id, token).catch(() => null);
  if (response?.status === 401) redirect(loginUrl);
  if (response?.status === 404) redirect(errorUrl("inaccessible"));
  if (!response?.ok) redirect(errorUrl("indisponible"));

  revalidatePath("/notifications");
  revalidatePath("/");
  if (unreadOnly && page > 1) {
    const remaining = await getNotifications(token, true, (page - 1) * NOTIFICATIONS_PAGE_SIZE, 1);
    if (remaining.state === "ready" && remaining.data.length === 0) {
      redirect(notificationListUrl(page - 1, true, undefined, locale));
    }
  }
  redirect(returnTo);
}
