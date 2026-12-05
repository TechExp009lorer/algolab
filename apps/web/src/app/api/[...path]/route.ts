/**
 * Same-origin proxy to the FastAPI backend.
 *
 * The browser only ever talks to the Next.js origin, so session cookies are first-party and no
 * credentials or API URLs are exposed to client code. The target is read at runtime from
 * API_INTERNAL_URL (e.g. http://api:8000 in Docker). Response bodies are streamed through
 * unchanged, which keeps Server-Sent Events and CSV downloads working.
 */
import type { NextRequest } from "next/server";

const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  "transfer-encoding",
  "upgrade",
  "host",
  "content-length",
]);

async function forward(request: NextRequest, context: RouteContext<"/api/[...path]">): Promise<Response> {
  const { path } = await context.params;
  const target = new URL(`/api/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`, API_INTERNAL_URL);

  const headers = new Headers();
  request.headers.forEach((value, key) => {
    if (!HOP_BY_HOP.has(key.toLowerCase())) headers.set(key, value);
  });
  headers.set("x-forwarded-proto", request.nextUrl.protocol.replace(":", ""));
  const host = request.headers.get("host");
  if (host) headers.set("x-forwarded-host", host);

  const init: RequestInit & { duplex?: "half" } = {
    method: request.method,
    headers,
    redirect: "manual",
    cache: "no-store",
    signal: request.signal,
  };
  if (request.method !== "GET" && request.method !== "HEAD") {
    init.body = request.body;
    init.duplex = "half";
  }

  let upstream: Response;
  try {
    upstream = await fetch(target, init);
  } catch {
    return Response.json(
      { error: { code: "api_unreachable", message: "The AlgoLab API is not reachable. Is it running?" } },
      { status: 502 },
    );
  }

  const responseHeaders = new Headers();
  upstream.headers.forEach((value, key) => {
    const lower = key.toLowerCase();
    // fetch() already decoded the body, so the encoding/length headers no longer apply
    if (!HOP_BY_HOP.has(lower) && lower !== "content-encoding" && lower !== "set-cookie") {
      responseHeaders.set(key, value);
    }
  });
  for (const cookie of upstream.headers.getSetCookie()) responseHeaders.append("set-cookie", cookie);

  return new Response(upstream.body, { status: upstream.status, statusText: upstream.statusText, headers: responseHeaders });
}

export { forward as DELETE, forward as GET, forward as PATCH, forward as POST, forward as PUT };
