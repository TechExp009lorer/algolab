import { screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { NAV_ITEMS } from "@/components/layout/nav";
import { me } from "@/test/fixtures";
import { navigation } from "@/test/navigation";
import { mockApi, renderWithClient } from "@/test/utils";

vi.mock("next-themes", () => ({ useTheme: () => ({ resolvedTheme: "dark", setTheme: vi.fn() }) }));

describe("AppShell navigation", () => {
  beforeEach(() => {
    navigation.replace.mockReset();
    navigation.pathname = "/backtests/abc";
  });

  it("renders every section and marks the current one", async () => {
    mockApi([{ match: /\/auth\/me$/, body: me }]);
    renderWithClient(
      <AppShell>
        <p>page content</p>
      </AppShell>,
    );
    expect(screen.getByText("page content")).toBeInTheDocument();
    const nav = screen.getAllByRole("navigation", { name: "Main" })[0];
    for (const item of NAV_ITEMS) {
      expect(nav).toContainElement(screen.getAllByRole("link", { name: item.label })[0]);
    }
    expect(screen.getAllByRole("link", { name: "Backtests" })[0]).toHaveAttribute("aria-current", "page");
    expect(screen.getAllByRole("link", { name: "Dashboard" })[0]).not.toHaveAttribute("aria-current");
    expect(await screen.findByText("Ada Lovelace")).toBeInTheDocument();
    expect(screen.getAllByText(/No real money is involved/).length).toBeGreaterThan(0);
  });

  it("redirects to login when the session has expired", async () => {
    mockApi([{ match: /\/auth\/me$/, status: 401, body: { error: { code: "unauthorized", message: "Your session has expired." } } }]);
    renderWithClient(
      <AppShell>
        <p>content</p>
      </AppShell>,
    );
    await waitFor(() => expect(navigation.replace).toHaveBeenCalledWith("/login?next=%2Fbacktests%2Fabc"));
  });
});
