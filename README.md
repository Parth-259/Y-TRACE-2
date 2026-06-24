# Y-TRACE INDIA

**A local-first forensic genomics platform for Indian state forensic labs.**
Y-chromosome STR profiling · mixture deconvolution · population-stratified DNA matching · immutable chain-of-custody · court-ready reports — in one web app.

> You feed in a DNA electropherogram (or click a demo), and the system calls alleles, estimates the number of contributors, deconvolves the mixture, computes a likelihood ratio against an India reference database, records every step in a tamper-evident hash chain, and produces a court-ready report.

---

## Table of contents
1. [What it does](#1-what-it-does)
2. [How it works (data flow)](#2-how-it-works-data-flow)
3. [What runs in the system](#3-what-runs-in-the-system-components)
4. [Tech stack](#4-tech-stack)
5. [Quick start (zero infrastructure)](#5-quick-start-zero-infrastructure)
6. [Feeding in your own data](#6-feeding-in-your-own-data)
7. [The screens](#7-the-screens)
8. [The analytical methods explained](#8-the-analytical-methods-explained)
9. [Roles & permissions](#9-roles--permissions)
10. [API reference](#10-api-reference)
11. [Configuration](#11-configuration)
12. [Database schema](#12-database-schema)
13. [Project structure](#13-project-structure)
14. [Testing](#14-testing)
15. [Deployment](#15-deployment)
16. [Privacy & security](#16-privacy--security)
17. [Troubleshooting](#17-troubleshooting)
18. [Production swaps / roadmap](#18-production-swaps--roadmap)

---

## 1. What it does

| Capability | What happens |
|---|---|
| **Allele calling** | Detects peaks in an electropherogram and calls Y-STR alleles across 16 loci (with stutter filtering). |
| **NOC estimation** | Estimates the number of contributors using a Bayesian occupancy model. |
| **Mixture deconvolution** | Separates a mixed sample into per-contributor profiles with match status. |
| **Likelihood ratio** | Computes LR against an India Y-STR reference DB, stratified by region/language, with per-locus (jackknife/SHAP-style) importance. |
| **Chain of custody** | Every event is written to a SHA-256 hash chain; a read-only verifier detects tampering. |
| **Court reports** | Generates a court-ready report (PDF via WeasyPrint, or styled HTML fallback) and "files" it to a mock e-Courts CIS endpoint. |
| **Field capture** | A mobile screen to photograph a lateral-flow strip and sync a binary Y/N + confidence. |

It is **dark-mode only**, styled as a "forensic console" (Bloomberg/Palantir/mission-control inspiration) using the design tokens in `app/static/css/design-tokens.css`.

---

## 2. How it works (data flow)

```
            ┌─────────────┐
 CSV trace ─▶  UPLOAD     │  (or "Demo" button synthesizes a trace)
            └──────┬──────┘
                   ▼
            ┌─────────────┐   scipy.signal.find_peaks + STR ladder + stutter filter
            │  EXTRACT/   │──▶ allele_caller.py  →  {locus: {alleles, confidence}}
            │  CALL       │
            └──────┬──────┘
                   ▼
            ┌─────────────┐   Bayesian occupancy model (Dirichlet/uniform-multinomial)
            │  NOC        │──▶ noc_estimator.py  →  {noc, posterior[1..5]}
            └──────┬──────┘
                   ▼
            ┌─────────────┐   frequency-ranked allele assignment + DB match status
            │  DECONVOLVE │──▶ mixture_deconv.py →  [contributor profiles]
            └──────┬──────┘
                   ▼
            ┌─────────────┐   p = matches / stratum (1/2N floor); LR = 1/p; jackknife SHAP
            │  MATCH + LR │──▶ lr_engine.py      →  {lr, frequency, shap_values}
            └──────┬──────┘
                   ▼
            ┌─────────────┐   results persisted on AnalysisRun; a custody block is appended
            │  REPORT      │──▶ report_builder.py → PDF/HTML  →  court_submit.py (receipt)
            └─────────────┘
```

Each stage is a function in `app/services/`. The orchestrator `pipeline.py` calls them in order and writes everything onto the `analysis_runs` row, so the UI just reads the row back.

---

## 3. What runs in the system (components)

In the **default profile** (what `Quick start` gives you), exactly **one process** runs:

- **`uvicorn` serving the FastAPI app** (`app.main:app`) on port 8000.
  - Serves the server-rendered HTML pages (Jinja2) and the JSON API.
  - Runs the analytical pipeline **synchronously, in-process** — no background workers needed.
  - Uses **SQLite** (`ytrace.db`, created automatically) — no database server needed.
  - On first start it **auto-creates tables and seeds** the reference DB + demo users (controlled by `SEED_DB`).

In the **production profile** (`docker-compose.yml`), four containers run: `app` (FastAPI), `worker` (Celery), `db` (PostgreSQL), `redis` (broker). The pipeline is dispatched to the Celery worker instead of running in-process.

**Making output visible:** the browser talks to FastAPI. Pages are rendered with Jinja2; live regions (KPIs, activity feed) refresh via **HTMX** polling; charts (electropherogram, NOC posterior, SHAP) are drawn client-side with **ECharts**; the dashboard map uses **Leaflet** fed by `/partials/region-density`. No build step, no Node — all front-end libs load from CDNs and the bespoke look comes from two CSS files.

---

## 4. Tech stack

- **Backend:** FastAPI (Python 3.11+), SQLModel (Pydantic + SQLAlchemy), JWT auth (`python-jose`), `bcrypt`.
- **Analytics:** NumPy + SciPy (peak detection), pure-Python Bayesian/LR math.
- **DB:** SQLite (default) / PostgreSQL (prod).
- **Async (optional):** Celery + Redis.
- **PDF:** WeasyPrint (optional; HTML fallback always works).
- **Frontend:** Jinja2 + HTMX + ECharts + Leaflet + custom CSS design tokens.
- **Infra:** Docker, docker-compose, Render (`render.yaml`), GitHub Actions (ruff + pytest).

---

## 5. Quick start (zero infrastructure)

> Requires **Python 3.11, 3.12, or 3.13**. (As of now SciPy has **no wheel for Python 3.14** — see [Troubleshooting](#17-troubleshooting).)

```bash
cd Y-TRACE

# 1. Create a virtualenv with a supported Python (example uses 3.11)
python3.11 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run it
python run.py          # or: uvicorn app.main:app --reload
```

Open **http://localhost:8000** → you'll land on the login page.

**Demo logins** (seeded automatically):

| Role | Email | Password |
|---|---|---|
| Lab Scientist | `scientist@ytrace.in` | `scientist123` |
| Lab Supervisor | `supervisor@ytrace.in` | `supervisor123` |
| Field Officer | `field@ytrace.in` | `field123` |

**Try the full flow in 30 seconds:**
1. Log in as the **scientist**.
2. Go to **Sample Analysis** → click **“Demo: mixture”**. The pipeline runs and the electropherogram, NOC chart, and LR appear.
3. Click **“Generate Court Report”** → open the report.
4. Visit **Mixture Deconvolution** to see contributor cards + SHAP chart for that run.
5. Visit **Chain of Custody**, pick the case, click **Verify Integrity** → `CHAIN INTACT`.
6. Log in as **supervisor** to **sign** and **file** the report (gets a mock e-Courts receipt).

---

## 6. Feeding in your own data

The thing you "fit into the software" is an **electropherogram trace** as a 2-column CSV:

```csv
base_pair,rfu
80,5.1
81,4.8
...
100,1503.2     <- a peak here (≈100 bp) is called as DYS390 allele 24
...
```

- **Column 1** = base-pair position (x-axis). **Column 2** = RFU / relative fluorescence (y-axis).
- A header row is optional; non-numeric rows are ignored.
- Peaks above **200 RFU** (configurable) are detected; their base-pair position is mapped to a **locus + allele** using the STR ladder in `allele_caller.py` (`LADDER`). Stutter peaks (an `n-1` allele below 15% of the parent peak) are filtered.

Upload it on the **Sample Analysis** page (or `POST /analysis/run` with a `file=` field). Don’t have a real trace yet? The **Demo** buttons synthesize a valid trace from a known profile, so you can exercise the whole system immediately.

> **Adapting the ladder to a real kit:** the bp→allele mapping is the only kit-specific part. Edit the `LADDER` dictionary in `app/services/allele_caller.py` to match your kit's bins; the calling logic is unchanged.

---

## 7. The screens

| Page | Route | Purpose |
|---|---|---|
| **Forensic Console (Dashboard)** | `/dashboard` | KPI cards (HTMX 30s poll), India regional-density map (Leaflet), live activity feed, recent cases. DNA helix watermark. |
| **Sample Analysis** | `/analysis` | Upload/demo a trace, run the pipeline, see the electropherogram, pipeline step tracker, NOC posterior, LR. Generate a report. |
| **Mixture Deconvolution** | `/deconvolution` | NOC posterior bars, contributor cards (Major/Minor/Unknown), jackknife/SHAP locus-importance chart for the latest run. |
| **Population DB** | `/population` | Query builder (region & language chips + per-locus alleles). LR hero stat, frequency statement, SHAP. |
| **Chain of Custody** | `/custody` | Monospace ledger of hash-chained events; **Verify Integrity** scans the chain and flags tampering. |
| **Court Reports** | `/reports` | Preview the report; supervisor **sign-off** and **file to e-Courts**. |
| **Field Capture** | `/field` | Mobile (390px) camera reticle to capture + sync a lateral-flow strip. |

---

## 8. The analytical methods explained

- **Allele calling (`allele_caller.py`)** — `scipy.signal.find_peaks` over the trace; each peak’s bp is converted to an allele via the ladder; an `n-1` stutter under 15% of its parent is dropped; confidence blends peak height and prominence.
- **NOC (`noc_estimator.py`)** — closed-form occupancy probability `P(d distinct alleles | N contributors, a alleles) = C(a,d)·Surj(N,d)/aᴺ`. Per-locus likelihoods multiply under a uniform prior over 1–5; the MAP estimate, never below the max-allele floor, is the NOC.
- **Deconvolution (`mixture_deconv.py`)** — at each locus the observed alleles are assigned to contributors by descending population frequency; each profile is scored by the product of marginal frequencies; match status comes from the reference DB (exact = Matched, ≥70% loci = Partial, else Unknown).
- **LR (`lr_engine.py`)** — `p = matches/stratum` with a `1/(2N)` floor; `LR = 1/p`. Jackknife importance: drop each locus, recompute the LR, report the delta. (With the seeded 480-record DB and 12 loci, exact full-haplotype matches are ~0, so the LR sits at the `2N` floor ≈ 960 — realistic for a small DB; LR grows with database size.)
- **Custody (`custody_chain.py`)** — genesis `previous_hash = "0"*64`; `block_hash = SHA256(index|timestamp|event|actor|description|prev)`. Verification re-hashes from genesis; it is strictly **read-only**. (Timestamps are canonicalised to naive-UTC so the hash survives the SQLite round-trip.)
- **Report (`report_builder.py`)** — renders `report_template.html`; WeasyPrint → PDF if installed, else a styled `.html` file. **Court filing (`court_submit.py`)** returns a deterministic mock receipt.

---

## 9. Roles & permissions

| Action | Scientist | Supervisor | Field |
|---|:--:|:--:|:--:|
| View cases / custody | ✓ | ✓ | ✓ |
| Create case · run analysis · query DB · generate report | ✓ | ✓ | ✗ |
| Sign report · file to court | ✗ | ✓ | ✗ |
| Field sync | ✗ | ✗ | ✓ |

Enforced by the `require_role([...])` dependency in `app/deps.py`. Auth accepts a JWT via `Authorization: Bearer` (API) **or** an `access_token` cookie (browser UI).

---

## 10. API reference

```
POST   /auth/login                  {email,password} -> {access_token, role}
GET    /auth/me

GET    /cases                       list cases
POST   /cases                       create case (auto YTI/YYYY/DEL/NNN)
GET    /cases/{id}
PATCH  /cases/{id}

POST   /analysis/run                multipart: case_id, sample_type, file? or demo=single|mixture
GET    /analysis/{id}/status        {status, progress_pct}
GET    /analysis/{id}/result        full pipeline output
GET    /analysis/{id}/trace         downsampled trace + allele markers (for charts)

POST   /population/query            {haplotype, region[], language_group[]} -> {lr, frequency, shap_values, ...}

GET    /custody/{case_id}           ledger
POST   /custody/{case_id}           add event
GET    /custody/{case_id}/verify    {valid, blocks_verified, failed_at}

POST   /reports/generate            {case_id, analysis_run_id} -> report
GET    /reports/{id}/preview        inline PDF/HTML
POST   /reports/{id}/sign           (supervisor)
POST   /reports/{id}/file           (supervisor) -> court receipt

POST   /field/sync                  (field) multipart: case_id, image
GET    /field/sync/{sync_id}/result

GET    /health                      liveness + pipeline mode
GET    /docs                        interactive OpenAPI (Swagger UI)
```

Interactive API docs are always at **http://localhost:8000/docs**.

---

## 11. Configuration

Copy `.env.example` → `.env`. Key variables:

| Var | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./ytrace.db` | SQLite locally; set a `postgresql://…` URL for prod. |
| `PIPELINE_MODE` | `sync` | `sync` (in-process) or `celery` (needs Redis + worker). |
| `SECRET_KEY` | dev value | **Change in production** — signs JWTs. |
| `SEED_DB` | `true` | Seed reference DB + demo users/case on startup. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | JWT lifetime. |
| `UPLOAD_DIR` / `MAX_UPLOAD_MB` | `./uploads` / `50` | Upload storage + size cap. |
| `ECOURTS_API_URL` / `ECOURTS_API_KEY` | mock | Court API (swap for real CIS in prod). |

---

## 12. Database schema

`users`, `cases`, `samples`, `analysis_runs` (JSON columns for allele_calls / noc_posterior / mixture_profiles / shap_values), `custody_blocks` (hash chain), `haplotype_records` (reference DB), `reports`. Tables are created automatically on startup (`init_db()`); see `app/models/` for the exact fields.

---

## 13. Project structure

```
Y-TRACE/
├── app/
│   ├── main.py            # FastAPI factory + lifespan (init_db + seed)
│   ├── config.py          # Pydantic settings
│   ├── database.py        # engine + session
│   ├── security.py        # bcrypt + JWT
│   ├── deps.py            # current-user + require_role guards
│   ├── schemas.py         # Pydantic response models
│   ├── templating.py      # Jinja2 instance + filters
│   ├── models/            # SQLModel tables
│   ├── routers/           # auth, cases, analysis, population, custody, reports, field, pages, partials
│   ├── services/          # allele_caller, noc_estimator, mixture_deconv, lr_engine, custody_chain, pipeline, report_builder, court_submit
│   ├── workers/tasks.py   # Celery wrapper (optional)
│   ├── templates/         # base + 7 screens + report_template + partials/
│   └── static/            # css (design-tokens, components), js (charts, india-map, field-capture), img
├── data/seed/seed.py      # reference DB + demo users/case
├── tests/                 # allele caller, LR engine, custody chain, API e2e
├── Dockerfile · docker-compose.yml · render.yaml
├── requirements.txt · requirements-dev.txt · pyproject.toml
└── .github/workflows/ci.yml
```

---

## 14. Testing

```bash
pip install -r requirements-dev.txt
pytest            # 14 tests: allele calling, LR (=1/p, floor, SHAP), custody (genesis/verify/tamper), API e2e
ruff check .      # lint
ruff format .     # format
```

CI (`.github/workflows/ci.yml`) runs ruff + pytest on every push.

---

## 15. Deployment

### A. Production-like, one command (Docker Compose — Postgres + Redis + Celery)
```bash
docker compose up --build
```
Brings up `db`, `redis`, `app` (port 8000), and a Celery `worker`. The app is configured for `PIPELINE_MODE=celery` and a Postgres `DATABASE_URL` in the compose file.

### B. Render.com
`render.yaml` defines a web service (`uvicorn app.main:app`). Set `DATABASE_URL` to a managed Postgres instance in the dashboard; `SECRET_KEY` is auto-generated. Push to GitHub and create a Blueprint from the repo.

### C. Enable real PDF export (WeasyPrint)
PDF falls back to HTML unless WeasyPrint + native libs are present.
- macOS: `brew install pango cairo gdk-pixbuf libffi` then `pip install weasyprint`
- Debian/Docker: uncomment the `apt-get` block in the `Dockerfile`, then `pip install weasyprint`

---

## 16. Privacy & security

- **Runs entirely locally / on your own infra.** No third-party analytics or telemetry. The dashboard map uses **no external tiles** (regional markers only), so nothing about a case leaves the machine.
- Passwords are bcrypt-hashed; sessions are JWT.
- The custody chain is tamper-evident (any edit breaks every downstream hash).
- **Before production:** set a strong `SECRET_KEY`, serve over HTTPS, switch to Postgres, and replace the e-Courts mock with the authenticated CIS API.

---

## 17. Troubleshooting

- **`scipy` fails to install / "metadata-generation-failed" / asks for a Fortran compiler** → you’re on **Python 3.14**, which has no SciPy wheel yet. Use Python 3.11–3.13 to build the venv (`python3.11 -m venv .venv`).
- **`password cannot be longer than 72 bytes`** → an old passlib/bcrypt clash; this project uses `bcrypt` directly and truncates to 72 bytes, so a clean `pip install -r requirements.txt` resolves it.
- **Report opens as HTML, not PDF** → WeasyPrint isn’t installed; see [15C](#15-deployment). The HTML report is fully styled and printable in the meantime.
- **Camera doesn’t open on Field Capture** → browsers only allow `getUserMedia` on `https://` or `localhost`. The status line will prompt you.
- **Reset everything** → stop the server and delete `ytrace.db` (and `uploads/`, `reports_out/`); it re-seeds on next start.

---

## 18. Production swaps / roadmap

- Replace the synthetic STR `LADDER` with your real kit's allele bins.
- Grow `haplotype_records` with a real, vetted India Y-STR dataset (LR scales with N).
- Swap the e-Courts mock in `court_submit.py` for the authenticated CIS API.
- Move uploads to S3-compatible storage; enable Celery for heavy batches.
- Add Alembic migrations (models are migration-ready) and audit-log retention policies.

---

*Y-TRACE INDIA v1.0.0 — built for forensic accuracy, restraint, and trust. Prepared with BNSS 2024 forensic-evidence provisions in mind.*
