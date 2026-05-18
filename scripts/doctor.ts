import { $ } from "bun";
import { existsSync } from "node:fs";
import { join } from "node:path";

type CheckStatus = "pass" | "warn" | "fail";

type CheckResult = {
  name: string;
  status: CheckStatus;
  detail: string;
};

const root = join(import.meta.dir, "..");
const backend = join(root, "backend");
const dbPath = process.env.SANDBOX_DB_PATH ?? join(root, ".data", "hivemind-sandbox.sqlite");

async function commandText(command: { quiet: () => Promise<{ stdout: { toString(): string }; stderr: { toString(): string } }> }): Promise<string> {
  const result = await command.quiet();
  return result.stdout.toString().trim() || result.stderr.toString().trim();
}

async function check(name: string, fn: () => Promise<CheckResult>): Promise<CheckResult> {
  try {
    return await fn();
  } catch (error) {
    return {
      name,
      status: "fail",
      detail: error instanceof Error ? error.message : String(error),
    };
  }
}

async function urlStatus(url: string): Promise<CheckResult["status"]> {
  try {
    const response = await fetch(url);
    return response.ok ? "pass" : "warn";
  } catch {
    return "warn";
  }
}

const checks = await Promise.all([
  check("Bun", async () => ({
    name: "Bun",
    status: "pass",
    detail: await commandText($`bun --version`),
  })),
  check("Python", async () => ({
    name: "Python",
    status: "pass",
    detail: await commandText($`python3 --version`),
  })),
  check("uv", async () => ({
    name: "uv",
    status: "pass",
    detail: await commandText($`uv --version`),
  })),
  check("Frontend dependencies", async () => ({
    name: "Frontend dependencies",
    status: existsSync(join(root, "node_modules")) ? "pass" : "fail",
    detail: existsSync(join(root, "node_modules")) ? "node_modules exists" : "Run bun install",
  })),
  check("Backend dependencies", async () => {
    process.chdir(backend);
    const detail = await commandText($`uv run python -c "import fastapi, sqlalchemy, langgraph; print('imports ok')"`);
    process.chdir(root);
    return {
      name: "Backend dependencies",
      status: "pass",
      detail,
    };
  }),
  check("SQLite database", async () => ({
    name: "SQLite database",
    status: existsSync(dbPath) ? "pass" : "warn",
    detail: existsSync(dbPath) ? dbPath : `Not created yet at ${dbPath}. Run bun run setup.`,
  })),
  check("Backend health", async () => {
    const status = await urlStatus("http://localhost:8000/health");
    return {
      name: "Backend health",
      status,
      detail: status === "pass" ? "http://localhost:8000/health is reachable" : "Backend is not running on http://localhost:8000",
    };
  }),
  check("Frontend dev server", async () => {
    const status = await urlStatus("http://localhost:3000");
    return {
      name: "Frontend dev server",
      status,
      detail: status === "pass" ? "http://localhost:3000 is reachable" : "Frontend is not running on http://localhost:3000",
    };
  }),
]);

const marker: Record<CheckStatus, string> = {
  pass: "OK",
  warn: "WARN",
  fail: "FAIL",
};

for (const result of checks) {
  console.log(`${marker[result.status].padEnd(4)} ${result.name}: ${result.detail}`);
}

const failed = checks.filter((result) => result.status === "fail");
const warned = checks.filter((result) => result.status === "warn");

console.log("");
if (failed.length > 0) {
  console.log(`Doctor found ${failed.length} blocking issue(s).`);
  process.exit(1);
}

if (warned.length > 0) {
  console.log(`Doctor found ${warned.length} warning(s). These are expected if the dev server is not running yet.`);
  process.exit(0);
}

console.log("Doctor found no issues.");
