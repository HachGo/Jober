# job_get: Development Design (develop.md)

Version 0.1 · 2026-12-10
Related docs: [req.md](req.md) (requirements, IDs like MEM-2), [prototype.md](prototype.md) (screens)

---

## 1. Architecture overview

```
┌────────────────────── Windows PC ──────────────────────┐
│  job_get desktop app (Tauri 2)                          │
│  ┌──────────────────────┐   ┌────────────────────────┐ │
│  │ UI: React + TS       │◄─►│ Rust core              │ │
│  │ TanStack Query       │   │ tray, notifications,   │ │
│  │  + offline persister │   │ updater                │ │
│  └──────────────────────┘   │ store crate:           │ │
│                             │  Vault → Credential Mgr│ │
│                             │  Cache → cache.redb    │ │
│                             └───────────┬────────────┘ │
└─────────────────────────────────────────┼──────────────┘
                                          │ HTTPS (REST + SSE)
┌──────────────────────── Cloud (China region) ──────────────────────────┐
│  API server (FastAPI)                                                   │
│   auth · profile · memory · jobs · feed · tracker · resume · chat · pay │
│        │                    │                         │                  │
│  PostgreSQL + pgvector    Redis (cache, queue, rate)   Object storage    │
│        ▲                    │                        (resumes, PDFs)     │
│        │              Workers (Celery)                                   │
│        └──── crawl → extract (LLM) → dedup → match → brief → notify      │
│                                   │                                      │
│                       LLM API (CAC-filed model) + embedding model        │
└──────────────────────────────────────────────────────────────────────────┘
```

Key rule: **all heavy work and all paid-feature checks run on the server.** The desktop app is a fast, good-looking client with a local cache.

What stays on the user's PC (all of it disposable; the account's data is on the server):

| What | Where | Code |
| --- | --- | --- |
| The app | `%LOCALAPPDATA%\job_get\` (NSIS, per user) or `Program Files` (MSI) | installer |
| Refresh token | Windows Credential Manager, service = app identifier, account `refresh_token` | `apps/desktop/src-tauri/store/src/vault.rs` |
| Access token | memory only (15 min) | `apps/desktop/src/lib/session.ts` |
| Offline cache: last good response of every query, 7 days; emptied on logout, ignored after an app update | `%LOCALAPPDATA%\com.jobget.desktop\cache.redb` | `apps/desktop/src-tauri/store/src/cache.rs`, `apps/desktop/src/lib/offline.ts` |
| Theme, language, the non-secret profile shown before the network answers | webview localStorage, `%LOCALAPPDATA%\com.jobget.desktop\EBWebView\` | `apps/desktop/src/lib/prefs.ts`, `apps/desktop/src/lib/session.ts` |

The uninstaller's "delete app data" box removes the `com.jobget.desktop` folder; logging out first also removes the credential.

## 2. Tech stack

| Layer | Choice | Notes |
| --- | --- | --- |
| Desktop shell | Tauri 2 (Rust) | Uses WebView2 (built into Windows 10/11). Small installer |
| UI | React 18+ + TypeScript + Vite | |
| UI kit | Tailwind CSS + shadcn/ui (Radix) + lucide icons | Design tokens in prototype.md |
| Animation | Framer Motion | Keep under 200 ms |
| Data fetching | TanStack Query | Caching, retries, background refresh |
| Local state | Zustand | Small global state (user, theme) |
| Local cache | redb (pure-Rust embedded key-value file) behind TanStack Query's per-query persister | Offline feed, tracker. Not SQLite: rusqlite can only build SQLite from C source on Windows, and the cache needs no SQL |
| Tauri plugins | notification, updater, autostart, global-shortcut, single-instance, deep-link, store | |
| Token storage | Windows Credential Manager (keyring-core + windows-native-keyring-store) | Never in plain files |
| Backend | Python 3.12 + FastAPI + Pydantic v2 + SQLAlchemy 2 + Alembic | |
| Workers | Celery + Redis (beat for schedules) | |
| Crawler | httpx + selectolax; Playwright for JS pages | |
| Database | PostgreSQL 16 + pgvector | |
| Search | PostgreSQL full text (zhparser for Chinese) at first | Meilisearch later |
| LLM | A CAC-filed Chinese model via API (e.g. Qwen / DeepSeek); behind an `LLMClient` interface so we can switch | |
| Embeddings | bge-m3 (self-hosted) or provider API | 1024-dim |
| PDF | PyMuPDF (read); Typst or WeasyPrint (write resume PDFs) | |
| Infra | Alibaba Cloud or Tencent Cloud: 1 to 2 ECS, managed Postgres, Redis, OSS | Docker Compose first |
| CI/CD | GitHub Actions: lint, test, build signed Windows installer | |
| Monitoring | Sentry (app + API), Prometheus + Grafana (workers) | |

## 3. Repository layout (monorepo)

```
job_get/
├─ apps/
│  ├─ desktop/            # Tauri app
│  │  ├─ src/             # React UI
│  │  │  ├─ pages/        # Feed, JobDetail, Tracker, Resume, Chat, Memory, Sources, Settings, Upgrade
│  │  │  ├─ components/   # shared UI (JobCard, MatchBadge, ...)
│  │  │  ├─ api/          # generated API client (from OpenAPI)
│  │  │  └─ i18n/         # zh-CN.json, en.json
│  │  └─ src-tauri/       # Rust: tray, notify, cache, updater
│  └─ admin/              # small internal web admin (sources review, reports)
├─ server/
│  ├─ api/                # FastAPI routers
│  ├─ core/               # config, auth, db, llm client
│  ├─ domain/             # profile, memory, jobs, matching, resume, billing
│  ├─ workers/            # celery tasks: crawl, extract, dedup, match, brief
│  ├─ extractors/         # per-ATS parsers (moka, beisen, workday, ...)
│  ├─ prompts/            # versioned prompt files + JSON schemas
│  └─ tests/
├─ data/
│  ├─ sources_seed.yaml   # preset company sources
│  └─ eval/               # labelled pages for extraction tests
└─ docs/                  # req.md, develop.md, prototype.md
```

## 4. Data model (PostgreSQL)

```sql
create table users (
  id uuid primary key, phone text unique, wechat_openid text unique,
  email text unique, plan text not null default 'free',      -- free | vip
  vip_until timestamptz, locale text default 'zh-CN',
  created_at timestamptz default now(), deleted_at timestamptz
);

create table profiles (
  user_id uuid primary key references users,
  school text, major text, degree text, grad_year int,
  skills text[], experiences jsonb, projects jsonb, awards jsonb,
  targets jsonb,                -- roles, cities, company_types, job_type, start_date
  embedding vector(1024), updated_at timestamptz
);

create table memories (
  id uuid primary key, user_id uuid references users,
  type text not null,           -- fact | hard_rule | soft_pref | instruction | history | learned
  text text not null,           -- human readable: "Only Shanghai or Hangzhou"
  value jsonb,                  -- machine readable: {"field":"city","op":"in","values":["上海","杭州"]}
  source text not null,         -- user | resume | inferred | system
  confirmed boolean default true,
  weight real default 1.0,      -- for soft prefs
  expires_at timestamptz, created_at timestamptz default now(),
  embedding vector(1024)
);

create table companies (id uuid primary key, name text, aliases text[], industry text,
  size text, type text,         -- big_tech | soe | foreign | startup | outsourcing ...
  logo_url text);

create table sources (
  id uuid primary key, url text not null, kind text,   -- campus_page | ats | school | user
  ats text, company_id uuid references companies, owner_user_id uuid references users,
  interval_min int default 1440, last_crawled_at timestamptz, last_hash text,
  status text default 'active', fail_count int default 0
);

create table jobs (
  id uuid primary key, company_id uuid references companies,
  title text, norm_title text, job_type text,          -- intern | fulltime
  cities text[], degree text, grad_years int4range, deadline date,
  description text, requirements text, apply_url text, salary text,
  first_seen timestamptz, last_seen timestamptz, is_open boolean default true,
  embedding vector(1024)
);

create table job_sources (
  id uuid primary key, job_id uuid references jobs, source_id uuid references sources,
  raw_url text, text_hash text, extracted jsonb, prompt_version text, fetched_at timestamptz
);

create table user_jobs (        -- feed state + tracker
  user_id uuid, job_id uuid, score real, reason text,
  state text,                   -- new | seen | saved | hidden | applied | test | interview | offer | rejected
  hide_reason text, notes text, dates jsonb, updated_at timestamptz,
  primary key (user_id, job_id)
);

create table resume_versions (id uuid primary key, user_id uuid, job_id uuid,
  content jsonb, pdf_key text, created_at timestamptz);

create table usage_counters (user_id uuid, feature text, period text, used int,
  primary key (user_id, feature, period));   -- e.g. ('…','resume_tailor','2027-02', 2)

create table orders (id uuid primary key, user_id uuid, plan text, amount_cents int,
  channel text, status text, paid_at timestamptz, provider_txn text);
```

Indexes: `jobs(is_open, deadline)`, HNSW on `jobs.embedding` and `memories.embedding`, GIN on `jobs.cities`, unique `job_sources(source_id, text_hash)`.

## 5. API (REST, JSON, `/v1`)

| Method | Path | Purpose | Req ID |
| --- | --- | --- | --- |
| POST | /auth/sms/send | Send SMS code (rate-limited) | ACC-1 |
| POST | /auth/sms/verify | Verify, return access + refresh token | ACC-1 |
| POST | /auth/refresh | New access token | ACC-4 |
| DELETE | /me | Delete account | ACC-6 |
| POST | /profile/resume | Upload resume → parse job id | PRO-1 |
| GET/PUT | /profile | Read / update profile | PRO-2 |
| GET | /memories | List memories | MEM-6 |
| POST | /memories/parse | Plain text → proposed memory (not saved) | MEM-3 |
| POST/PUT/DELETE | /memories/{id} | Save / edit / delete | MEM-6 |
| POST | /memories/{id}/confirm | Confirm a learned memory | MEM-4 |
| GET | /feed?cursor&filters | Ranked jobs | FEED-1 |
| GET | /jobs/{id} | Job detail with sources | FEED-6 |
| PUT | /user-jobs/{job_id} | Save / hide / move tracker state | FEED-5, TRK-2 |
| POST | /jobs/{id}/report | Report wrong info | FEED-7 |
| POST | /sources/preview | URL → extracted jobs (not saved) | SRC-2 |
| POST/GET/DELETE | /sources | Manage user sources | SRC-2 |
| POST | /resume/gap | Gap report for job | RES-1 |
| POST | /resume/tailor | Rewrite suggestions | RES-2 |
| POST | /resume/export | Build PDF → download URL | RES-4 |
| POST | /chat (SSE stream) | Agent chat | CHAT-1 |
| GET | /brief/today | Today's brief | NTF-1 |
| GET | /billing/plans | Plans and prices | PAY-1 |
| POST | /billing/orders | Create order → QR code | PAY-2 |
| POST | /billing/notify/{channel} | Payment callback (WeChat / Alipay) | PAY-2 |
| GET | /me/usage | Usage counters | PAY-4 |

Errors use `{ "code": "VIP_REQUIRED", "message": "...", "limit": 3, "used": 3 }`. The UI shows the upgrade dialog on `VIP_REQUIRED`.

Auth: short-lived JWT access token (15 min) + refresh token (30 days, rotated, stored server-side so it can be revoked).

## 6. Crawl and extraction pipeline

Celery beat schedules `crawl_source(source_id)` by each source's `interval_min`.

1. **Fetch.** httpx first; if the page is JS-rendered (empty body or known site), use Playwright. Obey robots.txt, 1 request / 3 s per domain, real User-Agent with contact page. Never log in.
2. **Change check.** Clean the HTML to main text (readability). Hash it. If hash equals `last_hash`, stop (no LLM cost).
3. **Route.**
   - Known ATS (Moka, 北森, Workday, Greenhouse, Lever) → deterministic parser in `extractors/` (usually their JSON API used by the public page).
   - List page → LLM "list mode": return job links + titles; enqueue each detail page.
   - Detail page → LLM "detail mode".
4. **LLM extraction.** Model returns JSON validated by Pydantic. Schema:

```json
{
  "company": "string", "title": "string", "job_type": "intern|fulltime",
  "cities": ["string"], "degree": "bachelor|master|phd|any|null",
  "grad_years": [2027, 2027], "deadline": "YYYY-MM-DD|null",
  "description": "string", "requirements": ["string"],
  "apply_url": "string", "salary": "string|null", "confidence": 0.0
}
```

   Prompt rules: copy facts only from the page; use null when missing; never guess dates. Save `prompt_version`.
5. **Validate.** Date is real and not in the past by more than 1 year; apply_url is http(s); company maps to `companies` (alias match, else create pending). Low confidence → admin review queue.
6. **Dedup.** Candidate = same company + same job_type + overlapping cities. Same job if normalized title equal, or embedding cosine > 0.92 and title similarity > 0.8. Then add a `job_sources` row to the existing job instead of a new job.
7. **Close detection.** If a job is missing from its source in 2 crawls in a row, and no other source has it → `is_open = false`.
8. **Fan-out.** New jobs trigger `match_new_jobs` for users whose hard rules allow them.

Failure handling: `fail_count` +1 on error; after 5 fails set `status='broken'` and alert in admin. A source that suddenly returns 0 jobs also alerts.

## 7. Memory system

**Write paths**
- `POST /memories/parse`: LLM converts plain text to `{type, text, value}`. Hard rules must map to a supported filter (`city`, `company_type`, `company`, `job_type`, `degree`, `keyword_exclude`, `min_years`). If it cannot map, save as soft_pref and tell the user.
- Resume parse creates `fact` memories (source = resume).
- Tracker changes create `history` memories.
- Nightly `learn_patterns` task: looks at the last 14 days of save / hide. If a feature (company_type, city, skill keyword) has 5+ hides and 0 saves, create a `learned` memory with `confirmed = false` and show a prompt in the app. Never auto-confirm.

**Read paths**
- Hard rules → compiled to SQL `WHERE` clauses. Enforced by code, not by the LLM (MEM-2).
- Soft prefs → ranking boosts.
- For every LLM call (brief, tailor, chat): build context = all instructions + all hard rules + top 8 other memories by embedding similarity to the task. Keep under ~1,500 tokens.
- Expired memories (`expires_at < now()`) are ignored and shown as "expired" in the UI.

## 8. Matching and ranking

1. **Filter (SQL):** open jobs, user's hard rules, grad year / degree / job type fits, not hidden.
2. **Score:**
   `score = 0.55 * cos(profile_emb, job_emb) + 0.20 * target_role_match + 0.15 * soft_pref_boost + 0.10 * freshness`
   (weights in config; tune later from saves / hides).
3. **Reason:** LLM writes a one-line reason for the top 20 per user per day only (cost control). Cached in `user_jobs.reason`.
4. Feed sorts by: new since last visit, then score; deadline within 3 days gets a badge.

## 9. Resume tailor

- Input: profile (facts only), job, user instructions (e.g. tone).
- Step 1 `gap`: returns `{missing_skills[], weak_bullets[{original, problem}], keywords[]}`.
- Step 2 `tailor`: returns `[{section, original, suggestion, reason, uses_fact_ids[]}]`.
- **Guardrail:** each suggestion must list the profile fact IDs it uses. A checker rejects suggestions that mention companies, numbers, or skills not in the profile (string + LLM check). Rejected items are dropped, never shown.
- Usage counter incremented only on success. Check plan before calling the LLM.
- Output labelled as AI-generated (Chinese AI labelling rules).

## 10. Agent chat (phase 2)

- Server-side agent loop with tool calling. Tools map to existing domain services: `search_jobs`, `get_job`, `save_job`, `hide_job`, `add_source`, `tailor_resume`, `update_tracker`, `set_reminder`, `add_memory`.
- Tools that change data return a "pending action" to the UI; the user taps Confirm (CHAT-3).
- Streamed to the app with SSE. Max 6 tool steps per message.
- Chat history is summarized to `history` memories weekly; raw chat kept 90 days.

## 11. Billing and VIP

- `require_feature(user, feature)` decorator on each paid endpoint: checks `plan`, `vip_until`, and `usage_counters`. Returns `VIP_REQUIRED` if blocked.
- Payment flow: app calls `POST /billing/orders` → server creates WeChat Pay Native / Alipay precreate order → app shows QR → provider calls `/billing/notify` → server verifies signature, marks paid, extends `vip_until` → app polls `/me` (or SSE) and unlocks.
- Never trust the client for plan status. The desktop app only hides / shows UI.
- Limits live in config (`limits.yaml`) so pricing can change without a release.

## 12. Desktop app details

- **Startup speed:** render last cached feed from SQLite first, then refresh in background.
- **Tray:** close button hides to tray (ask once); tray menu: Open, Today's brief, Pause notifications, Quit.
- **Notifications:** Rust side polls `/brief/today` and deadlines every 30 min (or on server push later) and shows Windows toast notifications; click opens the job.
- **Global shortcut:** Ctrl+Shift+J opens chat (configurable).
- **Single instance:** second launch focuses the existing window.
- **Deep link:** `jobget://job/{id}` from email brief.
- **Updater:** Tauri updater with signed update manifests on OSS/CDN; check on start and every 6 h.
- **Installer:** NSIS installer, per-user install (no admin needed). Sign with an EV or OV code-signing certificate to avoid SmartScreen warnings.
- **i18n:** all strings in `i18n/*.json`; default zh-CN.

## 13. Security and privacy

- HTTPS everywhere, HSTS. Rate limits on auth and LLM endpoints (per user and per IP).
- Resumes stored encrypted in OSS (server-side encryption); signed URLs expire in 10 min.
- PII never sent to logs. LLM calls send only needed fields.
- Account delete: hard-delete personal data within 15 days; keep anonymous billing records as law requires.
- Prompt injection: crawled page text is wrapped as data; extraction output is schema-validated; agent tools that write need user confirmation.

## 14. Environments and deployment

| Env | Purpose | Notes |
| --- | --- | --- |
| local | Dev | docker compose: postgres, redis, api, worker |
| staging | Test builds | Separate DB; beta channel for the updater |
| prod | Users | China region; daily DB backups, 7-day point-in-time restore |

Release: tag → GitHub Actions builds signed installer → uploads to OSS → updates the updater manifest (beta first, then stable).

### Configuration

Every value that differs between environments is a variable, set in one place:

| Variable | Read by | Where to set it |
| --- | --- | --- |
| `VITE_API_URL` | desktop build: baked into the app, and its origin added to the CSP `connect-src` (`apps/desktop/scripts/tauri.mjs`) | `apps/desktop/.env.development` (localhost), `.env.production.local`, or the GitHub Actions variable. Release builds stop if it is missing or not https |
| `RELEASE_VERSION` | CI: app and installer version, from the tag | `.github/workflows/build-windows.yml` |
| `JOBGET_*` | server (`server/jobget/core/config.py`), e.g. `JOBGET_DATABASE_URL`, `JOBGET_CORS_ORIGINS` | `server/.env` (see `server/.env.example`) |

Constants that are not per environment (cache max age, storage keys) live in `apps/desktop/src/lib/config.ts` and `apps/desktop/src-tauri/src/store.rs`, not where they are used.

## 15. Testing

- **Unit tests:** pytest for domain logic (rules → SQL, dedup, limits), Vitest for UI logic (`pnpm test`), `cargo test -p jobget-store` for the vault and the offline cache.
- **Extraction eval:** `data/eval/` with 200+ labelled pages; CI fails if field accuracy drops below 95% (deadline 98%).
- **Resume guardrail eval:** 50 cases; zero invented facts allowed.
- **E2E:** Playwright against the desktop web view for login → onboarding → feed → save → tailor.
- **Load:** feed endpoint p95 < 300 ms at 200 req/s.

## 16. Development plan (MVP, about 8 weeks)

| Week | Backend | Desktop | Done when |
| --- | --- | --- | --- |
| 0 (Phase 0) | Extraction prototype on 50 pages; eval set | - | 90%+ fields correct |
| 1 | Repo, CI, auth (SMS), DB schema | Tauri shell, design system, login | Can log in |
| 2 | Resume parse, profile API | Onboarding screens | Profile saved |
| 3 | Crawler, 3 ATS parsers, LLM extractor | Feed UI with mock data | 100 companies crawled |
| 4 | Dedup, close detection, matching | Feed + filters + job detail on real data | Ranked feed works |
| 5 | Memory API, rules → SQL, learn_patterns | Memory page, add-rule box | Rules filter feed |
| 6 | Tracker, brief, notifications | Tracker board, tray, toasts | Reminders fire |
| 7 | Resume gap + tailor + PDF, usage limits | Resume screen, upgrade dialog (no pay) | Tailored PDF exported |
| 8 | Hardening, eval, 200 companies, staging | Polish, updater, signed installer | Beta to 20 students |

## 17. Conventions

- Python: ruff + mypy; FastAPI routers thin, logic in `domain/`.
- TS: eslint + prettier; strict mode; API client generated from OpenAPI (`openapi-typescript`).
- Commits: Conventional Commits. PRs need tests and a screenshot for UI changes.
- Prompts: versioned files in `server/prompts/`, each with an eval before change.
