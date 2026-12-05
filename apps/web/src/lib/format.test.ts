import { describe, expect, it } from "vitest";

import { formatMoney, formatPct, formatPrice, formatQty, formatWindow, tone, toNumber } from "@/lib/format";

describe("format helpers", () => {
  it("formats money with optional sign and treats missing values as a dash", () => {
    expect(formatMoney("1234.5")).toBe("$1,234.50");
    expect(formatMoney("-20", { sign: true })).toBe("-$20.00");
    expect(formatMoney("20", { sign: true })).toBe("+$20.00");
    expect(formatMoney(null)).toBe("—");
    expect(formatMoney("not-a-number")).toBe("—");
  });

  it("formats percentages with explicit sign", () => {
    expect(formatPct("23.4567")).toBe("+23.46%");
    expect(formatPct("-5")).toBe("-5.00%");
    expect(formatPct("12.3", { sign: false })).toBe("12.30%");
    expect(formatPct(undefined)).toBe("—");
  });

  it("formats prices with cents, and sub-dollar prices with six decimals", () => {
    expect(formatPrice(101735.69)).toBe("$101,735.69");
    expect(formatPrice("0.0123456")).toBe("$0.012346");
    expect(formatPrice(0)).toBe("$0.00");
  });

  it("keeps exact quantity precision without trailing zeros", () => {
    expect(formatQty("0.1230113400")).toBe("0.12301134");
    expect(formatQty("5.0000000000")).toBe("5");
    expect(formatQty("1234")).toBe("1,234");
  });

  it("derives P&L tone from the sign", () => {
    expect(tone("1.5")).toBe("positive");
    expect(tone("-0.01")).toBe("negative");
    expect(tone("0")).toBe("neutral");
    expect(tone(null)).toBe("neutral");
    expect(toNumber("12.5")).toBe(12.5);
  });

  it("renders an exclusive window end as the inclusive last day", () => {
    expect(formatWindow("2024-01-01T00:00:00Z", "2025-01-01T00:00:00Z")).toBe("Jan 01, 2024 → Dec 31, 2024");
  });
});
