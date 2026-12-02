# Nokri Seeker

AI-powered job seeking platform. A FastAPI backend made of self-contained modules, a React +
TypeScript frontend driven by route config, and a local MongoDB.

> **Status: Phase 1 (Foundation).** Auth with refresh-token rotation, roles and permissions,
> Admin Portal user management, audit log, theme tokens with light and dark mode, and both logo
> options. See [Roadmap](#roadmap).

```
backend/    FastAPI app (app/core = shared kernel, app/modules/* = features), CLI, tests
frontend/   React (Vite, TS strict, Mantine) — features/*, admin/* (lazy), shared/*
docker-compose.yml   optional: runs the API in a container against your host MongoDB
```

---

## 1. Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | 3.10+ | Installed only into a project venv; nothing is installed globally |
| Node.js | 20+ | npm packages are installed into `frontend/node_modules` only |
| MongoDB Community Server | 7+ | Runs locally as a Windows service |
| MongoDB Compass | any | Optional GUI |

### Install MongoDB Community Server and Compass (Windows)

1. Download the **MSI** from <https://www.mongodb.com/try/download/community>.
2. Run the installer and choose **Complete**. Keep **Install MongoD as a Service** checked, and
   keep **Install MongoDB Compass** checked.
3. The service starts automatically on `mongodb://localhost:27017`. You can check it in
   PowerShell with `Get-Service MongoDB`.
4. Open Compass and connect to `mongodb://localhost:27017`. The `nokriseeker` database appears
   after the first run.

---

## 2. Backend setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python -m pip install -e ".[dev]"
copy .env.example .env
.\.venv\Scripts\python -m cli generate-secrets   # paste the output into .env
```

Edit `.env` and set at least:

- `JWT_SECRET_KEY` and `ENCRYPTION_KEYS`, from `generate-secrets`
- `FIRST_ADMIN_EMAIL`, `FIRST_ADMIN_PASSWORD` and `FIRST_ADMIN_FULL_NAME`

Every setting is required. The app refuses to start if a value is missing or invalid, and the
error says which one.

### Create the first admin

```powershell
.\.venv\Scripts\python -m cli seed-admin
```

This command is safe to run more than once. The admin must change the password at first login.

### Run the API

```powershell
.\.venv\Scripts\python -m uvicorn --factory app.main:create_app --host 127.0.0.1 --port 9000 --reload
```

Interactive API docs (outside production) are at <http://127.0.0.1:9000/api/v1/docs>.

### Quality checks

```powershell
.\.venv\Scripts\python -m pytest            # uses a separate nokriseeker_test database
.\.venv\Scripts\python -m ruff check app cli tests
.\.venv\Scripts\python -m black --check app cli tests
.\.venv\Scripts\python -m mypy app cli
.\.venv\Scripts\lint-imports               # enforces module boundaries
```

---

## 3. Frontend setup

```powershell
cd frontend
npm install
copy .env.example .env
npm run dev            # http://localhost:5173 (API calls are proxied to the backend)
```

Other commands: `npm run build`, `npm run typecheck`, `npm run lint`, `npm run format`,
`npm test`.

Visit <http://localhost:5173/brand> to compare the two logo options. Set
`VITE_LOGO_VARIANT=target` or `lens` in `frontend/.env` to choose one.

---

## 4. Optional: Docker

```powershell
docker compose up --build
```

This runs only the API in a container. MongoDB stays on your machine, and the container reaches
it through `host.docker.internal`. In later phases the image gains LibreOffice, Tesseract and
WeasyPrint, so you don't have to install those on Windows.

---

## 5. Architecture in one minute

### Backend

- **`app/core`** is the shared kernel. It contains config (pydantic-settings), structured
  logging with secret redaction, the error envelope, Mongo connection, the DI container, plug-in
  registries, the event bus, the auth principal and permission guards, rate limiting,
  encryption, pagination and base repositories (including `OwnedRepository`, which scopes every
  query to the owner). Core never imports a module; `lint-imports` enforces this.
- **`app/modules/<name>`** is one module. Each has `manifest.py`, `router.py`, `service.py`,
  `repository.py`, `schemas.py` and `models.py`.
  - **`public.py`** is the only thing other modules may import. It holds a `Protocol` plus DTOs.
  - **`permissions.py`** and **`events.py`** are shared constants.
- **The manifest** declares the module's routers, admin routers, permissions, DI registrations,
  indexes, startup hooks and dependencies.
- **Loading:** modules are discovered automatically. You can switch them off with
  `DISABLED_MODULES`, but required modules can't be disabled.
- **API layout:** everything is under `/api/v1`. Admin routers are mounted under
  `/api/v1/admin`, behind the `admin:access` permission.
- **Roles** are data (`seeds/roles.json`, then the `roles` collection) that bundle permission
  strings. `*` grants everything.

### Frontend

- **`shared/`** contains:
  - the typed API client (`shared/api`), with single-flight token refresh and an `ApiError`
  - the session store and permission hooks (`shared/auth`)
  - theme tokens (`shared/theme/tokens.ts`), the only place colors exist; ESLint rejects hex
    colors elsewhere
  - the UI kit (`shared/ui`)
  - i18n (`shared/i18n/locales/<lang>/*.json`)
- **`features/<name>/`** owns its `pages/`, `api.ts` and `routes.tsx`. `routes.tsx` files are
  discovered automatically.
- **`admin/`** is the Admin Portal. It is lazy-loaded with its own layout and is reachable only
  with `admin:access`.
- **Routes:** each route declares `area`, `permission` and `nav`. The router and menus are built
  from these declarations and filtered by the user's permissions. `VITE_DISABLED_FEATURES` hides
  whole features.

---

## 6. How to add things

### A new backend module

1. Create `backend/app/modules/<name>/` with `__init__.py`, `public.py` (a Protocol and DTOs),
   `service.py`, `repository.py`, `router.py` and `manifest.py`.
2. In `manifest.py`, export `manifest = ModuleManifest(name=..., routers=[...],
   permissions=[...], register=..., ensure_indexes=..., depends_on=[...])`.
3. In `register`, bind your Protocol to the implementation:
   `container.register(MyPort, lambda c: MyService(...))`.
4. Add the module to the `independence` contract in `pyproject.toml`.
5. Add any new settings to `Settings` **and** to `.env.example`.

There is nothing to edit in `main.py`; the module is discovered on startup.

### A new adapter (job source, AI provider, file format, …)

Each swappable component has a `Registry` in its module. Write one class implementing the
interface and decorate it:

```python
@job_sources.register("remotive")
class RemotiveSource(JobSource): ...
```

Put the file in the module's `adapters/` package, which is imported automatically. The first adapter registries arrive in Phase 2.
Whether an adapter is enabled, and its settings, live in the database.

### A new frontend feature

1. Create `frontend/src/features/<name>/` with `pages/`, `api.ts` and `routes.tsx`.
2. Export `routes: AppRoute[]` from `routes.tsx`. Add `nav` to show it in the menu and
   `permission` to guard it.
3. Add the feature's text to `shared/i18n/locales/en/<namespace>.json`.

There is no central file to edit.

### A new language

Add `shared/i18n/locales/<lang>/*.json` and list the language in `VITE_SUPPORTED_LANGUAGES`.

---

## 7. Auto-apply (the `automation` module)

Per-user rules search Indeed and apply inside the user's **own** browser, so no board password is
ever stored. A rule = keywords + location + the CV to send + screener answers + a mode:

- `approve_first` (default): the run collects matching jobs and waits; the user ticks the ones to
  apply to and the runner applies only to those.
- `auto_submit`: the runner applies as it goes, within `max_per_day` per rule and the user's daily cap.

Every applied job becomes an Application (platform `indeed`, CV attached, note with the rule name)
and a row in `automation_applied`, which also makes re-runs skip jobs already applied to. Unknown
screener questions are never guessed: the item is marked `needs_input` with the questions listed.

Setup for a user:

1. Start Chrome with remote debugging and log in to Indeed there:
   `chrome.exe --remote-debugging-port=9222 --user-data-dir=%USERPROFILE%\auto-apply-chrome`
2. Auto-apply → Browser & limits: confirm the DevTools URL (`http://127.0.0.1:9222`) and a daily cap.
3. Add rules (e.g. "php developer" → PHP CV, "mern stack" → full-stack CV) and press **Run now**.

Settings: `AUTOMATION_*` in `.env` (`AUTOMATION_RUN_INLINE=true` executes runs in the API process;
`false` leaves them queued for the worker's `automation.process_queue` job). The runner is
`app/modules/automation/runner.py` (Playwright over CDP); tests inject a fake runner.

Job boards' terms restrict automation. Keep caps modest, prefer `approve_first`, and tell users
their board account is theirs to risk.

## 8. Assistant chat and MCP access (the `assistant` module)

One tool catalogue (`app/modules/assistant/tools.py`) powers two surfaces. Every tool names the
plan feature it needs and whether it changes data; handlers use only other modules' public ports.

- **Assistant** (`/assistant`, feature `assistant`): a chat where the user gives tasks in plain
  language. The agent loop runs server-side on the AI module (`AIPort.converse`, route
  `assistant`, Claude with tool use, quotas and usage logged like every other AI call): model
  turn, run the tools it asked for, repeat, up to `ASSISTANT_MAX_STEPS`. Runs in the background;
  the UI polls the conversation. History is append-only so thinking blocks replay unchanged.
  Emails are sent only after the user approves the exact draft in the chat.
- **My AI settings** (Assistant → My AI settings): per-user instructions appended to the
  built-in prompt (which always comes first), model (Quality = `AI_MODEL_WRITING`, Fast =
  `AI_MODEL_BULK`) and effort.
- **MCP access** (`/mcp`, feature `mcp`): personal keys (`nsk_…`, stored as hashes, read-only or
  read-write, revocable). The MCP endpoint is `POST {API_PREFIX}/mcp` (Streamable HTTP,
  stateless JSON-RPC). Connect Claude Code with:
  `claude mcp add --transport http nokri-seeker http://127.0.0.1:9000/api/v1/mcp --header "Authorization: Bearer nsk_…"`

Settings: `ASSISTANT_MAX_STEPS`, `ASSISTANT_TOOL_RESULT_MAX_CHARS`, `RATE_LIMIT_ASSISTANT`,
`RATE_LIMIT_MCP`.

## 9. Activity log (user-facing audit)

`GET {API_PREFIX}/activity` returns the signed-in user's own audit entries (filters: `category`
= `application|email|auto_apply|agent|access|settings`, `source`, dates). The **Activity** page
shows them, plus an **Emails** tab listing every email sent, failed, drafted or received as a reply.

Recorded: applications created / status changed / deleted, emails sent / failed / replies
matched, auto-apply runs started / reviewed / jobs applied, every *write* tool call made by the
assistant or an MCP client (read-only calls are not logged), MCP keys created / revoked, AI
settings changes. Each entry's `changes.source` says who acted: `app` (the user), `assistant`,
`mcp` or `auto-apply`, taken from `app.core.request_context.set_activity_source`. Modules log
with `AuditPort.record_quietly`, so a logging failure never fails the action itself.

## Roadmap

| Phase | Scope |
|---|---|
| **1 ✅** | Foundation: core, auth, roles, admin users, audit, frontend shell, branding |
| 2 | Document Toolkit (PDF/DOCX read/write/convert, OCR), file storage, document library |
| 3 | AI core (provider-agnostic routing, structured output, caching), usage tracking, quotas, admin usage dashboards |
| 4 | Candidate Intelligence: CV extraction, review and versioning, preferences, embeddings |
| 5 | Job sources (Remotive, RemoteOK, Arbeitnow, Jooble, JSearch, Rozee, manual/file import), Connections tab, dedup |
| 6 | Matching and job analysis (**MVP complete**) |
| 7–12 | Applications tracking, CV builder/tailoring, recruiter email (SMTP + on-demand IMAP), alerts, interview prep, admin analytics and hardening |
