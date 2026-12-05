import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach, vi } from "vitest";

afterEach(() => {
  cleanup();
  document.cookie = "algolab_csrf=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/";
});

// next/navigation is provided by the Next.js runtime; tests use a controllable stub.
vi.mock("next/navigation", async () => {
  const { navigation } = await import("./src/test/navigation");
  return {
    useRouter: () => ({ push: navigation.push, replace: navigation.replace, back: vi.fn(), prefetch: vi.fn(), refresh: vi.fn() }),
    usePathname: () => navigation.pathname,
    useSearchParams: () => navigation.search,
  };
});

// jsdom gaps needed by Radix UI and charts
class ResizeObserverStub {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = ResizeObserverStub as unknown as typeof ResizeObserver;
window.matchMedia =
  window.matchMedia ||
  ((query: string) =>
    ({
      matches: false,
      media: query,
      onchange: null,
      addListener: () => {},
      removeListener: () => {},
      addEventListener: () => {},
      removeEventListener: () => {},
      dispatchEvent: () => false,
    }) as MediaQueryList);
Element.prototype.scrollIntoView = Element.prototype.scrollIntoView || (() => {});
Element.prototype.hasPointerCapture = Element.prototype.hasPointerCapture || (() => false);
Element.prototype.releasePointerCapture = Element.prototype.releasePointerCapture || (() => {});
