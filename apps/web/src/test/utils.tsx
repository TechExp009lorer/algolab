import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, type RenderOptions } from "@testing-library/react";
import type { ReactElement, ReactNode } from "react";
import { vi } from "vitest";

import { TooltipProvider } from "@/components/ui/tooltip";

type Route = { method?: string; match: RegExp; status?: number; body: unknown | ((url: URL, init?: RequestInit) => unknown) };

/** Installs a fetch mock that answers API requests from a route table and records every call. */
export function mockApi(routes: Route[]) {
  const calls: { method: string; url: URL; body?: unknown; headers: Record<string, string> }[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init?.method ?? "GET").toUpperCase();
    const headers = (init?.headers ?? {}) as Record<string, string>;
    let body: unknown;
    if (typeof init?.body === "string") body = JSON.parse(init.body);
    calls.push({ method, url, body, headers });
    const route = routes.find((r) => (r.method ?? "GET") === method && r.match.test(url.pathname + url.search));
    if (!route) {
      return new Response(JSON.stringify({ error: { code: "not_found", message: `No mock for ${method} ${url.pathname}` } }), {
        status: 404,
        headers: { "content-type": "application/json" },
      });
    }
    const payload = typeof route.body === "function" ? route.body(url, init) : route.body;
    return new Response(JSON.stringify(payload), { status: route.status ?? 200, headers: { "content-type": "application/json" } });
  });
  vi.stubGlobal("fetch", fetchMock);
  return { fetchMock, calls };
}

export function renderWithClient(ui: ReactElement, options?: RenderOptions) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity }, mutations: { retry: false } } });
  function Wrapper({ children }: { children: ReactNode }) {
    return (
      <QueryClientProvider client={client}>
        <TooltipProvider>{children}</TooltipProvider>
      </QueryClientProvider>
    );
  }
  return { client, ...render(ui, { wrapper: Wrapper, ...options }) };
}
