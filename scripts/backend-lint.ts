import { $ } from "bun";
import { join } from "node:path";

const root = join(import.meta.dir, "..");

process.chdir(join(root, "backend"));
await $`uv run ruff check .`;
await $`uv run ruff format --check .`;
