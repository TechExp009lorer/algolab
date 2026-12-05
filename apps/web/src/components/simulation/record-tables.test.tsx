import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TradesTable } from "@/components/simulation/record-tables";
import { tradesPage } from "@/test/fixtures";

function query(data = tradesPage()) {
  return { data, isPending: false, isError: false, error: null, refetch: vi.fn() };
}

describe("TradesTable", () => {
  it("renders round trips with colored P&L", () => {
    render(<TradesTable query={query()} sort={{ sort: "seq", order: "asc" }} onSort={vi.fn()} onPage={vi.fn()} />);
    const rows = screen.getAllByRole("row");
    expect(rows).toHaveLength(4); // header + 3 trades
    const losing = within(rows[2]);
    expect(losing.getByText("-$521.00")).toHaveClass("text-negative");
    expect(within(rows[1]).getByText("+$979.00")).toHaveClass("text-positive");
  });

  it("requests server-side sorting from the column headers (keyboard accessible)", async () => {
    const onSort = vi.fn();
    render(<TradesTable query={query()} sort={{ sort: "seq", order: "asc" }} onSort={onSort} onPage={vi.fn()} />);
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: /Net P&L/ }));
    expect(onSort).toHaveBeenLastCalledWith({ sort: "net_pnl", order: "desc" });
    screen.getByRole("button", { name: /Return/ }).focus();
    await user.keyboard("{Enter}");
    expect(onSort).toHaveBeenLastCalledWith({ sort: "return_pct", order: "desc" });
  });

  it("toggles direction when the active column is clicked again and exposes aria-sort", async () => {
    const onSort = vi.fn();
    render(<TradesTable query={query()} sort={{ sort: "net_pnl", order: "desc" }} onSort={onSort} onPage={vi.fn()} />);
    expect(screen.getByRole("columnheader", { name: /Net P&L/ })).toHaveAttribute("aria-sort", "descending");
    await userEvent.setup().click(screen.getByRole("button", { name: /Net P&L/ }));
    expect(onSort).toHaveBeenLastCalledWith({ sort: "net_pnl", order: "asc" });
  });

  it("paginates and shows loading / empty / error states", async () => {
    const onPage = vi.fn();
    const many = { ...tradesPage(3), total: 45, pages: 3 };
    const { rerender } = render(<TradesTable query={query(many)} sort={{ sort: "seq", order: "asc" }} onSort={vi.fn()} onPage={onPage} />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Next page" }));
    expect(onPage).toHaveBeenCalledWith(2);

    rerender(<TradesTable query={{ ...query(), data: undefined, isPending: true }} sort={{ sort: "seq", order: "asc" }} onSort={vi.fn()} onPage={onPage} />);
    expect(screen.queryByRole("table")).not.toBeInTheDocument();

    rerender(<TradesTable query={query({ ...tradesPage(0), total: 0 })} sort={{ sort: "seq", order: "asc" }} onSort={vi.fn()} onPage={onPage} />);
    expect(screen.getByText("No completed round-trip trades")).toBeInTheDocument();

    rerender(
      <TradesTable
        query={{ ...query(), data: undefined, isError: true, error: new Error("boom") }}
        sort={{ sort: "seq", order: "asc" }}
        onSort={vi.fn()}
        onPage={onPage}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("boom");
  });
});
