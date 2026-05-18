import { $ } from "bun";
import { join } from "node:path";

const root = join(import.meta.dir, "..");

process.chdir(root);
await $`bun run setup`;

process.chdir(join(root, "backend"));
await $`uv run python -m pytest`;

process.chdir(root);
await $`bun run test:frontend`;
await $`bun scripts/e2e.ts`;

process.exit(0);
