import { $ } from "bun";
import { join } from "node:path";

const root = join(import.meta.dir, "..");

function cleanEnv() {
  const env = { ...process.env };
  delete env.NO_COLOR;
  return env;
}

async function waitFor(url: string, label: string) {
  const deadline = Date.now() + 60_000;
  let lastError: unknown = null;
  while (Date.now() < deadline) {
    try {
      const response = await fetch(url);
      if (response.ok) return;
    } catch (error) {
      lastError = error;
    }
    await Bun.sleep(250);
  }
  throw new Error(`Timed out waiting for ${label}: ${String(lastError)}`);
}

async function stopProcess(process: ReturnType<typeof Bun.spawn>) {
  process.kill();
  const exited = await Promise.race([process.exited.then(() => true), Bun.sleep(2_000).then(() => false)]);
  if (!exited) {
    process.kill("SIGKILL");
    await process.exited;
  }
}

async function listeningPids(port: number): Promise<number[]> {
  const process = Bun.spawn(["lsof", "-nP", `-iTCP:${port}`, "-sTCP:LISTEN", "-t"], {
    stdout: "pipe",
    stderr: "pipe",
  });
  const output = await new Response(process.stdout).text();
  await process.exited;
  return output
    .split("\n")
    .map((line) => Number(line.trim()))
    .filter((pid) => Number.isInteger(pid) && pid > 0);
}

async function stopPort(port: number) {
  for (const pid of await listeningPids(port)) {
    try {
      process.kill(pid);
    } catch {
      // The process may already have exited between lsof and kill.
    }
  }
  await Bun.sleep(500);
  for (const pid of await listeningPids(port)) {
    try {
      process.kill(pid, "SIGKILL");
    } catch {
      // The process may already have exited between lsof and kill.
    }
  }
}

process.chdir(root);
await $`bun run reset`;
await $`bun run build`;
await Promise.all([stopPort(3000), stopPort(8000)]);

const backend = Bun.spawn(["uv", "run", "python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"], {
  cwd: join(root, "backend"),
  env: cleanEnv(),
  stdout: "inherit",
  stderr: "inherit",
});

const frontend = Bun.spawn(["bun", "run", "start"], {
  cwd: root,
  env: cleanEnv(),
  stdout: "inherit",
  stderr: "inherit",
});

try {
  await waitFor("http://localhost:8000/health", "backend");
  await waitFor("http://localhost:3000", "frontend");
  await $`env -u NO_COLOR PLAYWRIGHT_SKIP_WEBSERVER=1 bunx playwright test`;
} finally {
  await Promise.allSettled([stopProcess(backend), stopProcess(frontend)]);
  await Promise.all([stopPort(3000), stopPort(8000)]);
}
