# DataMind AI — Local AI Data Analyst Platform

> Fully local, privacy-first AI data analyst. Zero cloud. Zero data exposure.

## Architecture

```
OpenClaw Agents ──► Ollama (Local LLM) ──► Analysis Results ──► PDF Report
     ↑                                                              ↓
FastAPI Backend ◄──────────────────────────────────────────── React Frontend
     ↑
PostgreSQL + MinIO
```

## Phase 1 Status: ✅ Foundation Complete

| Component         | Status  | Notes                          |
|-------------------|---------|--------------------------------|
| FastAPI Backend   | ✅ Done  | All routes scaffolded          |
| Auth (JWT + RBAC) | ✅ Done  | bcrypt + roles + permissions   |
| PostgreSQL Models | ✅ Done  | Users, Datasets, Jobs, Reports |
| MinIO Storage     | ✅ Done  | Dataset + report file storage  |
| Audit Logging     | ✅ Done  | Append-only, all actions       |
| Docker Compose    | ✅ Done  | Full stack in one command      |
| Test Suite        | ✅ Done  | Auth, security, dataset tests  |
| Nginx + TLS       | ✅ Done  | Reverse proxy + rate limiting  |
| Phase 2 Hooks     | ✅ Done  | Orchestrator stubs ready       |

## Quick Start

```bash
# 1. Clone and enter directory
cd datamind-ai

# 2. Run setup (generates secrets, certs, pulls models)
chmod +x scripts/setup-dev.sh && ./scripts/setup-dev.sh

# 3. Open in browser
open https://localhost

# 4. Login
# Email: admin@datamind.local
# Password: Admin1234! (CHANGE THIS!)
```

## Manual Setup

```bash
# Copy and configure environment
cp .env.example .env
# Edit .env with your secrets

# Generate TLS cert
mkdir -p nginx/certs
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
    -keyout nginx/certs/key.pem -out nginx/certs/cert.pem \
    -subj "/CN=localhost"

# Start stack
docker compose up -d --build

# Pull Ollama models
docker compose exec ollama ollama pull llama3.1:8b
docker compose exec ollama ollama pull qwen2.5-coder:7b
```

## API Reference

API docs available at `https://localhost/docs` (dev mode only).

```bash
# Login
curl -k -X POST https://localhost/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@datamind.local","password":"Admin1234!"}'

# Upload dataset
curl -k -X POST https://localhost/api/datasets/upload \
  -H "Authorization: Bearer <token>" \
  -F "file=@data.csv" \
  -F "name=My Dataset"

# Run analysis
curl -k -X POST https://localhost/api/analysis/run \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"dataset_id":"<id>","problem_statement":"Analyze sales trends"}'
```

## Running Tests

```bash
# Install test deps locally
cd backend && pip install -r requirements.txt pytest-asyncio aiosqlite

# Run all tests
pytest tests/ -v

# Run only unit tests (no Docker needed)
pytest tests/ -v -m unit

# Run with coverage
pytest tests/ --cov=. --cov-report=html
```

## Project Structure

```
datamind-ai/
├── docker-compose.yml         ← Full stack definition
├── .env.example               ← Configuration template
├── backend/
│   ├── main.py                ← FastAPI app entry point
│   ├── core/
│   │   ├── config.py          ← Pydantic settings
│   │   ├── database.py        ← SQLAlchemy async engine
│   │   ├── security.py        ← JWT + bcrypt + RBAC
│   │   └── storage.py         ← MinIO client wrapper
│   ├── models/
│   │   ├── user.py            ← User ORM model
│   │   ├── dataset.py         ← Dataset ORM model
│   │   ├── analysis.py        ← AnalysisJob + Report models
│   │   └── audit.py           ← AuditLog model
│   ├── api/
│   │   ├── schemas.py         ← Pydantic request/response schemas
│   │   ├── routes/
│   │   │   ├── auth.py        ← Login, register, refresh, me
│   │   │   ├── datasets.py    ← Upload, list, get, delete
│   │   │   ├── analysis.py    ← Run, status, follow-up, WS
│   │   │   ├── reports.py     ← List, get, download, share
│   │   │   └── admin.py       ← Users, audit logs, health
│   │   └── middleware/
│   │       ├── auth_middleware.py  ← JWT + RBAC dependencies
│   │       └── audit_middleware.py ← log_action() helper
│   └── tests/
│       ├── conftest.py        ← Pytest fixtures
│       ├── test_auth.py
│       ├── test_datasets.py
│       └── test_security.py
├── nginx/
│   └── nginx.conf             ← TLS + proxy + rate limiting
├── database/
│   └── init.sql               ← DB initialization
└── scripts/
    ├── setup-dev.sh           ← One-shot dev setup
    └── health-check.sh        ← Quick health check
```

## Phases

| Phase | What | Status |
|-------|------|--------|
| **Phase 1** | Foundation — Backend, Auth, DB, Storage, Docker | ✅ **Complete** |
| **Phase 2** | AI Core — OpenClaw agents, Ollama, analysis engine | 🔜 Next |
| **Phase 3** | Frontend — React UI, upload, real-time progress | 🔜 Planned |
| **Phase 4** | Production hardening, monitoring, CI/CD | 🔜 Planned |

## Default Credentials

| Service | URL | Credentials |
|---------|-----|-------------|
| App | https://localhost | admin@datamind.local / Admin1234! |
| MinIO Console | http://localhost:9001 | See .env MINIO_ACCESS_KEY/SECRET_KEY |
| PostgreSQL | localhost:5432 | datamind / See .env DB_PASSWORD |

**⚠️ Change all default passwords before using with real data.**

---

## Phase 3 — Frontend Complete ✅

### Tech Stack
- **React 18** + **TypeScript** — fully typed, no `any` in app code
- **Tailwind CSS** with custom dark palette (gray-950 base)
- **React Router v6** — SPA routing with protected routes
- **TanStack Query** — server state, caching, refetching
- **Zustand** — auth store with JWT refresh
- **Custom WebSocket hook** — live progress updates from analysis jobs
- **DM Sans** + **Syne** + **JetBrains Mono** — distinctive type system

### Pages
| Route | Page | Description |
|---|---|---|
| `/login` | LoginPage | JWT auth, remember session |
| `/` | DashboardPage | Stats, recent datasets & reports |
| `/upload` | UploadPage | Drag-drop upload + analysis launch |
| `/analysis/:jobId` | AnalysisPage | Real-time WebSocket progress |
| `/reports` | ReportsPage | Searchable report list |
| `/reports/:id` | ReportDetailPage | Findings, recommendations, follow-up Q&A |
| `/admin` | AdminPage | Users, audit logs, system health |

### Key UX Details
- **Drag-and-drop** file upload with progress bar
- **WebSocket** live progress: step-by-step agent log stream
- **Follow-up Q&A** on every report — ask natural language questions
- **Pre-signed download URLs** for PDF and HTML reports
- **Role-based nav** — Admin link only visible to admins
- **Session persistence** — tokens stored in localStorage, auto-refreshed
- **Toast notifications** for admin actions
- **Error states** on every page
