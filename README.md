# Sift — local research with receipts

Sift is a local, single-user web app for chatting with Ollama or LM Studio and researching with verifiable citations. The application—not the language model—controls query planning, search, page retrieval, extraction, passage ranking, evidence selection, and citation validation.

## What is implemented

- **Provider-independent chat:** Ollama and LM Studio model discovery, health checks, streaming, cancellation, bounded history, saved conversations, and provider switching.
- **Research:** Fast (3 pages/1 round), Research (8 pages/2 rounds), and Deep (12 pages/3 rounds); structured editable queries, concurrent searches/fetches, bounded follow-up search, source/date filters, and progress events.
- **Evidence:** SearXNG, optional Brave/Tavily/Exa adapters, URL canonicalization, domain diversity, near-duplicate detection, Trafilatura/BeautifulSoup extraction, pypdf, BM25 passage selection, and source-specific evidence inspection.
- **Persistence:** SQLite WAL storage for conversations, settings, research reports, exact selected passages, and TTL caches. Alembic schema revision support; interrupted runs are marked on restart.
- **UI:** Responsive React/TypeScript interface, streamed Markdown answers, citation validation, source sidebar, saved reports, settings, and Markdown export.
- **Safety:** Loopback defaults, restricted CORS, raw HTML disabled, safe links, download/redirect/concurrency limits, private-network blocking on every hop, and validated-IP TCP connections with original-host TLS verification. Webpages are explicitly treated as untrusted data.

## Prerequisites

- Windows with Python 3.11+ and Node.js 22.18+.
- Ollama (`http://127.0.0.1:11434`) or LM Studio (`http://127.0.0.1:1234`) with a loaded chat model.
- For web research, an **existing SearXNG instance** with JSON responses enabled. No Docker Compose service is included. The app does not silently substitute public SearXNG instances.

## Install and run

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".\backend[dev]"
npm install
npm --prefix frontend install
Copy-Item .env.example .env
npm run dev
```

Open http://127.0.0.1:5173. FastAPI listens on http://127.0.0.1:8000 and serves its OpenAPI UI at `/docs`. Data is stored in `data/research_chat.db`.

Select **Settings** to configure model URLs, model IDs, an optional research model, reasoning suppression, search providers, SearXNG URL, mode/budgets, timeouts, cache TTL, and domain/date filters.

Reasoning models may consume their entire token budget before producing visible text. Structured planning disables reasoning using the verified LM Studio `reasoning_effort: none` option (and Ollama `think: false`). Chat output exhaustion produces an actionable error; increase the output limit or enable **Disable reasoning when supported**. Avoid keeping two large models loaded simultaneously on a small GPU.

## Verify

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m ruff check backend/app backend/tests
npm --prefix frontend test -- --run
npm --prefix frontend run build
npm --prefix frontend exec playwright install chromium
npm --prefix frontend run test:e2e
```

The browser tests mock backend APIs and exercise real chat streaming, editable research plans, citations, evidence inspection, and export. No arbitrary page requests are made by browser tests.

## API flow

- `GET /api/providers/{ollama|lmstudio}/models` and `/health`
- `GET|PUT /api/settings`
- `GET|POST /api/conversations`; `GET|DELETE /api/conversations/{id}`
- `POST /api/chat` — SSE events (`run_start`, `delta`, `done`, `error`)
- `POST /api/research/plan` — model-generated editable queries with fallback
- `POST /api/research` — SSE status, queries, sources, evidence, answer deltas, warnings, completion
- `POST /api/runs/{id}/cancel`
- `GET /api/conversations/{id}/research`; `GET /api/research/{run_id}`
- `GET /api/research/{run_id}/export.md`
- `DELETE /api/cache`

Only successfully extracted sources can receive `[S1]`-style IDs. Unknown model-generated markers remain unlinked and produce warnings. A valid marker proves registry membership, not factual support; inspect passages and assess claims separately.

## Netlify deployment (frontend)

The repository includes `netlify.toml`. In Netlify, choose **Add new project → Import an existing project → GitHub → alvescrafter/sift-local-research**. Netlify detects these settings:

- **Build command:** `npm --prefix frontend ci && npm --prefix frontend run build`
- **Publish directory:** `frontend/dist`
- **Node:** 22

Set this environment variable in **Site configuration → Environment variables** before deploying:

```dotenv
VITE_API_BASE_URL=https://your-fastapi-service.example.com/api
```

Deploy FastAPI separately on a service that supports long-lived streaming responses and persistent storage. On that backend, set `FRONTEND_ORIGINS` to your exact Netlify URL, for example `https://your-site.netlify.app`, and use HTTPS. Do not expose a local Ollama/LM Studio server or an unauthenticated private research backend to the public Internet.

Without `VITE_API_BASE_URL`, the UI uses the same-origin `/api` path. **Netlify's static hosting cannot run the included FastAPI backend.** Without a separately deployed backend, the hosted page can load but chat, research, settings, and persistence will not work. Netlify Functions would require a separate backend rewrite.

## Optional search APIs

Set keys in `.env`, enable the corresponding provider in Settings, and restart the backend. Secrets are not returned by the settings API or included in Markdown exports.

```dotenv
BRAVE_API_KEY=
TAVILY_API_KEY=
EXA_API_KEY=
```

## Evaluation

`evaluation/questions.json` contains 25 versioned questions: current events, niche technical topics, official documentation, conflicts, unanswerable questions, and retrieval failures. Fixtures cover no-content, JavaScript-only, and private-redirect cases. Live cases require an explicitly configured SearXNG instance and should record retrieval recall, valid citation rate, human-reviewed claim support, unsupported claims, uncertainty, latency, pages, and token estimates. The included catalog/fixtures are not a claim that all live factual evaluations have been run.

## Boundaries

This is a local single-user app, not an Internet-exposed or multi-user service. No authentication or desktop packaging is included. Arbitrary fetches disable environment proxies, reject private destinations, and connect only to resolved global IP addresses while retaining the original HTTPS hostname. Local-only model and SearXNG connections are intentionally separate.

RAG, embeddings/vector databases, autonomous crawling, OCR, JavaScript-heavy page extraction, and Tauri are deliberately deferred. JavaScript-only pages fail transparently; Playwright is used only for UI testing. Research is best-effort when individual pages or optional providers fail, but no readable evidence results in an explicit no-evidence response rather than a fabricated answer.
