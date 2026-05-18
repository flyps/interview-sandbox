import { $ } from "bun";

process.chdir(import.meta.dir + "/..");
await $`bun run setup`;
await $`concurrently -k -n backend,frontend -c blue,green "bun scripts/backend-dev.ts" "bun run frontend:dev"`;
