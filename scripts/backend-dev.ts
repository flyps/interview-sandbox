import { $ } from "bun";

process.chdir(import.meta.dir + "/../backend");
await $`uv run python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`;
