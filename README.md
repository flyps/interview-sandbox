# Flyps Interview Sandbox

Hi there! If you're reading this it probably means we'll have a technical interview coming.
This repo contains a small app we'll use during your the interview.

It's a multi-user AI chat workspace with:

- a FastAPI backend at http://localhost:8000
- a Vite + React frontend at http://localhost:3000
- a SQLite database in `.data/hivemind-sandbox.sqlite`
- a deterministic `mock-fast` assistant that streams responses
- optional live Anthropic responses through the `claude-4-6-sonnet` selector
- seeded demo users, projects, chats, and fictional estimates

You do not need to solve anything before the call. The point of getting the repo early is just to make sure it runs on your machine, so we can spend the interview on the actual task instead of setup.

## What To Expect

During the interview, we'll give you a list of small-to-medium implementation tasks based on this app.

You can use your usual setup: editor, terminal, browser, docs, and AI coding tools. We use AI coding agents daily, so we won't be judging you on how fast you can type the syntax of your favorite language. We're more interested in how you approach an unfamiliar codebase, how you steer tools, architect solutions, how you review generated code, and how you check that the change actually works. We'd also love to hear you talk through your assumptions and tradeoffs when they matter.

## Before The Interview

Please make sure you have these installed:

- Bun 1.2+ for frontend dependencies and project scripts: https://bun.sh
- Python 3.12+ for the FastAPI backend
- `uv` for backend dependency management: https://docs.astral.sh/uv/
- Git

Then run:

```bash
bun install
bun run doctor
bun run dev
```

Open http://localhost:3000 and log in with one of the demo users below.

If `bun run doctor` says the backend or frontend is unreachable before `bun run dev` is running, that's fine. Real dependency/setup problems are reported as failures.

For the full end-to-end test suite, install Playwright browsers once after dependencies are installed:

```bash
bunx playwright install
```

Optional:

- set `ANTHROPIC_API_KEY` if you want to try live Anthropic responses

## Useful Commands

```bash
bun run dev
```

Installs/syncs backend dependencies, initializes and seeds SQLite if empty, then starts the backend and frontend.
The frontend is served by Vite; use `VITE_API_BASE_URL` in `.env` if you need to point it at a different backend.

```bash
bun run doctor
```

Checks local prerequisites, dependency installation, database presence, and whether the backend/frontend dev servers are reachable.

```bash
bun run test:unit
```

Runs the fast verification path: backend pytest tests and frontend unit tests. This skips Playwright end-to-end tests.
Backend Python entry points are invoked through `uv run python -m ...` so they always use the uv-managed interpreter and dependencies, even if the repo is moved after `.venv` is created.

```bash
bun run lint
```

Runs frontend ESLint checks and backend Ruff checks, including backend format verification.

```bash
bun run format:backend
```

Applies Ruff auto-fixes and formatting to the FastAPI backend.

```bash
bun run build
```

Runs the TypeScript typecheck and Vite production build.

```bash
bun run start
```

Serves the built Vite app from `dist`. Run `bun run build` first.

```bash
bun run test
```

Runs backend pytest tests, frontend unit tests, and Playwright end-to-end tests.

```bash
bun run reset
```

Deletes local SQLite data and recreates the seeded sandbox state.

## App Map

The backend is a FastAPI app in `backend/app`.

- `main.py` defines HTTP routes, streaming responses, and API-level access checks
- `db.py` defines the SQLAlchemy models and SQLite session helpers
- `access.py` contains project and chat authorization helpers
- `assistant.py` contains the deterministic mock assistant path, optional Anthropic path, and LangGraph orchestration
- `estimate_tools.py` contains sandbox tool implementations for estimates and history search
- `seed.py` creates fake users, projects, chats, and fictional estimates

Deleting a chat removes its messages, assistant tool calls, and chat-scoped draft estimates so the local SQLite database stays internally consistent.

The frontend is a Vite + React app in `src`.

- `src/main.tsx` mounts the React app into `index.html`
- `src/globals.css` contains Tailwind and app-wide styles
- `src/components/HivemindSandboxApp.tsx` is the main workspace UI
- `src/components/ToolCallWidget.tsx` renders assistant tool-call details
- `src/lib/api.ts` contains API calls and SSE stream parsing
- `src/lib/types.ts` mirrors backend response shapes

The default assistant model is `mock-fast`. It is deterministic, works offline, and is what the tests use. The `claude-4-6-sonnet` selector exercises the optional live Anthropic path when `ANTHROPIC_API_KEY` is configured.

## Demo Users

- `alice@example.test`
- `bob@example.test`
- `carol@example.test`

Any non-empty password works. Unknown emails are created automatically.

## Live Anthropic Responses

You can skip this for the interview unless you specifically want to try it.

`mock-fast` stays the default so tests work offline. To use the live Anthropic path:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export ANTHROPIC_MODEL="claude-sonnet-4-5-20250929" # optional override
bun run dev
```

Then select `claude-4-6-sonnet` in the composer. The UI label is stable for the exercise; `ANTHROPIC_MODEL` controls the real Anthropic model id sent to the API.

If `ANTHROPIC_API_KEY` is missing, the assistant message is persisted as failed with a clear configuration error.

To run the paid live smoke test:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export RUN_LIVE_ANTHROPIC_TEST=1
bun run test:backend
```
