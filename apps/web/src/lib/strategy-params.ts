/**
 * Builds client-side validation for strategy parameters from the API's strategy definition
 * (parameter ranges + cross-field constraints). The server re-validates everything.
 */
import { z } from "zod";

import type { Strategy } from "@/lib/types";

export type ParamValues = Record<string, string>;

export function defaultParamValues(strategy: Strategy | undefined): ParamValues {
  if (!strategy) return {};
  return Object.fromEntries(strategy.parameters.map((p) => [p.name, String(p.default)]));
}

export function paramsSchema(strategy: Strategy | undefined) {
  if (!strategy) return z.record(z.string(), z.string());
  const shape: Record<string, z.ZodType<number>> = {};
  for (const p of strategy.parameters) {
    let field = z.coerce.number({ error: `${p.label} must be a number` });
    if (p.minimum !== null && p.minimum !== undefined) field = field.min(p.minimum, `${p.label} must be ≥ ${p.minimum}`);
    if (p.maximum !== null && p.maximum !== undefined) field = field.max(p.maximum, `${p.label} must be ≤ ${p.maximum}`);
    if (p.type === "integer") field = field.int(`${p.label} must be a whole number`);
    shape[p.name] = field;
  }
  return z.object(shape).superRefine((values, ctx) => {
    for (const c of strategy.constraints) {
      const left = values[c.left];
      const right = values[c.right];
      if (c.operator === "<" && typeof left === "number" && typeof right === "number" && !(left < right)) {
        ctx.addIssue({ code: "custom", path: [c.left], message: c.message });
      }
    }
  });
}

export function parseParams(strategy: Strategy, values: ParamValues): Record<string, number> {
  const out: Record<string, number> = {};
  for (const p of strategy.parameters) out[p.name] = Number(values[p.name]);
  return out;
}
