/**
 * Optimistic route protection: redirects based on the *presence* of the session cookie only.
 * Real authentication and authorization happen in the API on every request; a stale cookie is
 * cleared by the API's 401 response and the client then redirects to /login.
 */
import { NextResponse, type NextRequest } from "next/server";

const SESSION_COOKIE = "algolab_session";
const PROTECTED_PREFIXES = [
  "/dashboard",
  "/strategies",
  "/backtests",
  "/paper",
  "/portfolio",
  "/trades",
  "/market-data",
  "/settings",
];
const AUTH_PAGES = ["/login", "/register"];

export function proxy(request: NextRequest) {
  const { pathname, search } = request.nextUrl;
  const hasSession = request.cookies.has(SESSION_COOKIE);
  const isProtected = PROTECTED_PREFIXES.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  if (isProtected && !hasSession) {
    const url = new URL("/login", request.url);
    url.searchParams.set("next", `${pathname}${search}`);
    return NextResponse.redirect(url);
  }
  if (hasSession && AUTH_PAGES.includes(pathname)) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico|.*\\.[a-zA-Z0-9]+$).*)"],
};
