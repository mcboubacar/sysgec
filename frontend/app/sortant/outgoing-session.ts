import "server-only";
import { getCurrentUser } from "../../lib/api";
import { getAccessToken } from "../../lib/session";

type OutgoingSession = { status: 200; token: string } | { status: 401 | 403 | 412 | 503 };

// The original author comes from the server action closure, never from a form field.
export async function checkOutgoingSession(authorId: string): Promise<OutgoingSession> {
  const token = await getAccessToken();
  if (!token) return { status: 401 };
  const user = await getCurrentUser(token);
  if (user.state === "unauthenticated") return { status: user.status === 403 ? 403 : 401 };
  if (user.state !== "ready") return { status: 503 };
  if (!authorId || user.data.user_id !== authorId) return { status: 412 };
  return { status: 200, token };
}
