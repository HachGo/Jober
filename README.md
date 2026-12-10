# Jober (job_get)

Help people get job information: a Windows desktop AI agent that collects campus jobs into one
feed, remembers each student's rules, and tailors their resume per job.

Specs: [requirements](docs/req.md) · [screens](docs/prototype.md) · [technical design](docs/develop.md)

## Layout

```
apps/desktop/   React + TS UI (Vite, Tailwind) and src-tauri/ shell
server/         FastAPI API (jobget/), Alembic migrations, tests
data/           source seeds and extraction eval set (empty for now)
```

## Run locally

```sh
docker compose up -d                      # Postgres (5433) + Redis (6380)

cd server
uv sync
uv run alembic upgrade head
uv run uvicorn jobget.main:app --port 8010 --reload
uv run pytest                             # uses a separate jobget_test database

cd apps/desktop
pnpm install
pnpm dev                                  # http://localhost:1420
pnpm tauri dev                            # desktop window; needs Rust + WebView2
```

In local dev, SMS codes are not sent: the API returns the code and the login screen shows it.
