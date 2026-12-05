import { describe, expect, it } from "vitest";

import { defaultParamValues, paramsSchema, parseParams } from "@/lib/strategy-params";
import { smaStrategy } from "@/test/fixtures";

describe("strategy parameter validation", () => {
  const schema = paramsSchema(smaStrategy);

  it("accepts the documented defaults", () => {
    expect(schema.safeParse(defaultParamValues(smaStrategy)).success).toBe(true);
    expect(parseParams(smaStrategy, { fast_period: "10", slow_period: "30" })).toEqual({ fast_period: 10, slow_period: 30 });
  });

  it("enforces ranges and whole numbers", () => {
    const tooSmall = schema.safeParse({ fast_period: "1", slow_period: "50" });
    expect(tooSmall.success).toBe(false);
    expect(tooSmall.error?.issues[0]?.message).toBe("Fast SMA period must be ≥ 2");
    const fractional = schema.safeParse({ fast_period: "10.5", slow_period: "50" });
    expect(fractional.error?.issues[0]?.message).toBe("Fast SMA period must be a whole number");
    expect(schema.safeParse({ fast_period: "abc", slow_period: "50" }).success).toBe(false);
  });

  it("enforces the cross-field constraint from the API definition", () => {
    const result = schema.safeParse({ fast_period: "60", slow_period: "40" });
    expect(result.success).toBe(false);
    expect(result.error?.issues).toEqual([
      expect.objectContaining({ path: ["fast_period"], message: "Fast SMA period must be less than the slow SMA period." }),
    ]);
  });
});
