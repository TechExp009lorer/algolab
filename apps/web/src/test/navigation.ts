import { vi } from "vitest";

/** Controllable stand-in for next/navigation used by component tests (see vitest.setup.ts). */
export const navigation = {
  push: vi.fn(),
  replace: vi.fn(),
  pathname: "/dashboard",
  search: new URLSearchParams(),
};
