import { $ } from "bun";
import { rm } from "node:fs/promises";
import { join } from "node:path";

const root = join(import.meta.dir, "..");
await rm(join(root, ".data"), { recursive: true, force: true });
process.chdir(root);
await $`bun run setup`;
