import { $ } from "bun";
import { join } from "node:path";

const root = join(import.meta.dir, "..");

process.chdir(join(root, "backend"));
const check = await $`uv run ruff check --fix .`.nothrow();
await $`uv run ruff format .`;
if (check.exitCode !== 0) {
  await $`uv run ruff check .`;
}
