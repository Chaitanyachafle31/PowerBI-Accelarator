# ModelAudit — Power BI Semantic Model Auditor

`modelaudit_core` is a decoupled, deterministic Python library and CLI that parses Power BI files (`.pbix`, `.pbit`, and `.pbip`/TMDL folders) into a normalized Pydantic intermediate representation (`ModelIR`), runs deterministic best-practice rules, and computes a weighted 0–100 health score.

`modelaudit_api` wraps `modelaudit_core` in a FastAPI service (Phase 2 backend) with ephemeral streaming uploads, relationship-graph payloads, VertiPaq footprint summaries, and stateless CSV/Markdown/JSON report exports.

`web/` is the Phase 2 React 19 + TypeScript + Vite + Tailwind CSS frontend providing drag-and-drop uploads, score cards, a sortable/filterable findings table, an interactive `@xyflow/react` relationship diagram, VertiPaq column footprint charts, and report exports.

No raw table rows are persisted or emitted; uploaded/inspected archives are guarded against zip-slip and zip-bomb payloads, and M expressions redact common credential literals.

## Project Layout

```text
pbi_work/
├── pyproject.toml
├── requirements.txt          # Phase 1 core/CLI deps
├── requirements-api.txt      # Phase 2 core + FastAPI deps
├── Dockerfile                # CLI image
├── Dockerfile.api            # FastAPI image
├── docker-compose.yml        # Local hardened Docker setup
├── src/
│   ├── modelaudit_core/      # Zero-web-dependency core engine & CLI
│   │   ├── schemas.py
│   │   ├── security.py
│   │   ├── dax.py
│   │   ├── parsers/          # load_model(), pbixray, pbit, pbip/TMDL
│   │   ├── rules/            # Registry & 14 deterministic rules
│   │   ├── scorer.py
│   │   └── cli.py
│   └── modelaudit_api/       # FastAPI service layer (Phase 2)
│       ├── schemas.py        # API DTOs, ModelGraph, ColumnStatItem
│       ├── graph.py          # Relationship graph & VertiPaq top-columns
│       ├── exports.py        # Formula-safe CSV, Markdown, JSON exporters
│       ├── app.py            # Endpoints & security middleware
│       └── __main__.py       # Uvicorn launcher
├── web/                      # React 19 + TypeScript + Vite frontend (Phase 2)
│   ├── Dockerfile            # Multi-stage node:22-alpine -> nginx-unprivileged
│   ├── nginx.conf            # SPA fallback + /api/ proxy + 500m body limit
│   └── src/
│       ├── components/       # Upload, Summary, FindingsTable, Dialog, Diagram, VertiPaq, Metadata
│       ├── api.ts
│       ├── format.ts
│       └── types.ts
└── tests/
    ├── fixtures/
    │   └── Artificial_Intelligence_Sample.pbix
    ├── test_api.py
    ├── test_dax.py
    ├── test_security.py
    ├── test_pbit_and_rules.py
    └── test_pbix_integration.py
```

## Quick Start (Local `.venv`)

```powershell
# CLI (Phase 1 + Phase 3 .pbip/TMDL)
.\.venv\Scripts\python -m modelaudit_core tests\fixtures\Artificial_Intelligence_Sample.pbix --summary
.\.venv\Scripts\python -m modelaudit_core path\to\Model.pbip --summary

# API (Phase 2 backend)
.\.venv\Scripts\python -m modelaudit_api
# OpenAPI docs: http://127.0.0.1:8000/api/docs

# Tests & lint
.\.venv\Scripts\ruff check src tests
.\.venv\Scripts\python -m pytest -v
```

## API Endpoints (Phase 2)

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/health` | Service version, upload limit, supported formats |
| `GET` | `/api/rules` | Metadata catalog for all deterministic rules |
| `POST` | `/api/audit` | Multipart `.pbix`/`.pbit` upload (up to **500 MiB**) → `AuditReport` + `ModelGraph` + `top_columns` (ephemeral temp dir deleted immediately) |
| `POST` | `/api/export/{csv\|markdown\|json}` | Stateless export of an `AuditReport` with CSV formula-injection neutralization |

## Quick Start (Local Frontend Dev)

Requires Node.js LTS (`>=20`). Run the API in one terminal and Vite in another:

```powershell
# Terminal 1 — FastAPI backend
.\.venv\Scripts\python -m modelaudit_api

# Terminal 2 — React frontend (proxies /api -> http://127.0.0.1:8000)
Set-Location web
npm install
npm run dev
# Open http://127.0.0.1:5173
```

## Quick Start (Local Docker)

```powershell
# Run full stack (web on http://127.0.0.1:5173, API on http://127.0.0.1:8000)
docker compose up --build api web

# Run CLI one-off
docker compose --profile cli run --rm modelaudit /data/Artificial_Intelligence_Sample.pbix
```

## Implemented Best-Practice Rules (14 rules)

| Rule ID | Category | Severity | Formats |
| --- | --- | --- | --- |
| `REL_BIDIRECTIONAL_FILTER` | Modeling | High (2) | `.pbix`, `.pbit`, `.pbip` |
| `REL_MANY_TO_MANY` | Modeling | High (2) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_AUTO_DATE_TIME` | Performance | High (2) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_HIDE_FOREIGN_KEYS` | Modeling | Medium (1) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_DISCONNECTED_TABLE` | Modeling | Medium (1) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_INACTIVE_RELATIONSHIP` | Modeling | Info (0) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_NO_MEASURES` | Modeling | Medium (1) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_FLOAT_KEY_COLUMN` | Performance | High (2) | `.pbix`, `.pbit`, `.pbip` |
| `MODEL_WIDE_TABLE` | Performance | Medium (1) | `.pbix`, `.pbit`, `.pbip` |
| `DAX_DIVIDE_INSTEAD_OF_SLASH` | DAX | Medium (1) | `.pbix`, `.pbit`, `.pbip` |
| `DAX_AVOID_IFERROR` | DAX | High (2) | `.pbix`, `.pbit`, `.pbip` |
| `DAX_FILTER_TABLE_IN_CALCULATE` | Performance | Critical (3) | `.pbix`, `.pbit`, `.pbip` |
| `FMT_MEASURE_MISSING_FORMAT` | Formatting | Medium (1) | `.pbix` (when exposed), `.pbit`, `.pbip` |
| `PERF_HIGH_CARDINALITY_COLUMN` | Performance | Critical (3) | `.pbix` (VertiPaq stats) |

## Note on Format Metadata Limits

If a parser does not expose a property required by a rule (for example, `IsHidden` or `FormatString` in some `pbixray` versions, or VertiPaq statistics in `.pbit`), that rule is recorded in `skipped_rules` with a reason instead of producing false positives.
