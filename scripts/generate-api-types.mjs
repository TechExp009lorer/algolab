#!/usr/bin/env node
// Regenerates packages/shared/openapi.json and packages/shared/src/api.ts from the FastAPI app.
//
// Usage (repo root):  npm run generate:api-types
// Requires the Python environment in services/api (`cd services/api && uv sync`).
// CI runs this and fails if the committed files differ (schema drift between backend and frontend).
import { execFileSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import openapiTS, { astToString } from "openapi-typescript";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const apiDir = resolve(root, "services/api");
const python = process.env.ALGOLAB_PYTHON ?? resolve(apiDir, ".venv/bin/python");

const json = execFileSync(
  python,
  [
    "-c",
    "import json; from algolab.api.app import create_app; print(json.dumps(create_app().openapi(), indent=2, sort_keys=True))",
  ],
  { cwd: apiDir, env: { ...process.env, LOG_LEVEL: "WARNING" }, maxBuffer: 64 * 1024 * 1024 },
).toString();

const schema = JSON.parse(json);
writeFileSync(resolve(root, "packages/shared/openapi.json"), JSON.stringify(schema, null, 2) + "\n");

const ast = await openapiTS(schema, { alphabetize: true });
const header =
  "/**\n * AUTO-GENERATED from the AlgoLab FastAPI OpenAPI schema by scripts/generate-api-types.mjs.\n" +
  " * Do not edit by hand — run `npm run generate:api-types`.\n */\n\n";
writeFileSync(resolve(root, "packages/shared/src/api.ts"), header + astToString(ast));
console.log(`Generated packages/shared/src/api.ts (${Object.keys(schema.paths).length} paths)`);
