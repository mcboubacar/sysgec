import { NextResponse } from "next/server";
import { sessionCookieName, transactionCookieName } from "../../../../lib/session";

export function GET(request: Request) {
  const response = NextResponse.redirect(new URL("/", request.url));
  response.cookies.delete(sessionCookieName);
  response.cookies.delete(transactionCookieName);
  return response;
}
