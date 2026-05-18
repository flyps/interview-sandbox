import { $ } from "bun";
import { join } from "node:path";

const root = join(import.meta.dir, "..");
process.chdir(join(root, "backend"));

await $`uv sync`;
await $`uv run python -m app.seed`;
