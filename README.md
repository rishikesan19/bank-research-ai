# BankResearch AI

BankResearch AI is a finance-focused Retrieval-Augmented Generation application for annual
reports from Barclays, HSBC Holdings, Lloyds Banking Group, NatWest Group, and Standard
Chartered for 2023–2025. It preserves report provenance, applies deterministic finance rules,
and produces page-level citations.

The repository is designed to run locally or in containers. Live generation and embedding use
Amazon Bedrock; ordinary tests use mocks and do not require AWS.

## Architecture

```mermaid
flowchart LR
    PDF["Annual-report PDFs"] --> REG["Validation and registry"]
    REG --> PARSE["Batched local Docling<br/>PyMuPDF safety net"]
    PARSE --> CHUNK["Heading/table-aware chunks"]
    CHUNK --> EMB["Bedrock embeddings"]
    EMB --> Q["Qdrant"]
    UI["Streamlit"] --> API["FastAPI"]
    API --> CACHE["Redis cache and sessions"]
    API --> GRAPH["Controlled LangGraph workflow"]
    GRAPH --> RET["Filtered retrieval and reranking"]
    RET --> Q
    GRAPH --> CALC["Decimal finance calculations"]
    GRAPH --> CHAT["Bedrock chat"]
    CHAT --> CITE["Citation and consistency validation"]
```

The graph is bounded: classify, extract filters, retrieve, grade evidence, retry at most twice,
optionally calculate in Python, generate, validate citations and financial consistency, and
prepare the response. It is not an open-ended autonomous agent.

## Supported reports

| Company | Slug | Expected primary currency | Years |
|---|---|---|---|
| Barclays | `barclays` | GBP | 2023–2025 |
| HSBC Holdings | `hsbc` | USD | 2023–2025 |
| Lloyds Banking Group | `lloyds` | GBP | 2023–2025 |
| NatWest Group | `natwest` | GBP | 2023–2025 |
| Standard Chartered | `standard_chartered` | USD | 2023–2025 |

The primary currency is only a company-level default. Each table/chunk is inspected separately.

## Stack

Python 3.12, `uv`, LangChain, LangGraph, Amazon Bedrock, Qdrant, Redis, FastAPI,
Streamlit, Docling, PyMuPDF, Pydantic Settings, boto3, pytest, Ruff, and Docker Compose.

## Install

```bash
uv sync --all-groups
copy .env.example .env
```

On PowerShell:

```powershell
uv sync --all-groups
Copy-Item .env.example .env
```

The project pins Python to 3.12 in `pyproject.toml`; `uv` can provision it automatically.
Dependencies were added with `uv add`/`uv add --dev`.

## AWS Bedrock setup

Set `AWS_REGION`, `AWS_PROFILE`, `BEDROCK_CHAT_MODEL_ID`, and
`BEDROCK_EMBEDDING_MODEL_ID` in `.env`. Do not add access keys. Locally, authenticate using the
AWS named profile; in deployments, attach an IAM role. Ensure both models are enabled in the
configured region and that IAM allows `bedrock:InvokeModel` and streaming invocation if used.

Verify access:

```bash
uv run python -m bank_research_ai.cli check-bedrock
```

Errors distinguish missing credentials, denied access, validation/model-region problems, and
throttling. No credentials or full report context are logged.

## Qdrant and Redis

Start local infrastructure:

```bash
docker compose up -d qdrant redis
```

Qdrant uses HTTP 6333 and gRPC 6334; Redis uses 6379. Both have persistent named volumes and
health checks. The API continues without Redis but reports degraded caching/session health.
Qdrant is required for retrieval.

Create/status/delete the vector collection explicitly:

```bash
uv run python -m bank_research_ai.cli create-collection
uv run python -m bank_research_ai.cli collection-status
uv run python -m bank_research_ai.cli clear-collection --confirm
```

The application never destroys or recreates an existing collection automatically.

## Configuration

Copy `.env.example` and adjust it. Model IDs are intentionally blank. Core tuning settings are
`TOP_K`, `FINAL_CONTEXT_CHUNKS`, `CHUNK_SIZE_TOKENS`, `CHUNK_OVERLAP_TOKENS`,
`MIN_RETRIEVAL_SCORE`, `ENABLE_RERANKING`, and `CACHE_TTL_SECONDS`.

AWS keys must not be stored in `.env`. Configuration validation is handled by
`pydantic-settings`.

## Documents

Place PDFs anywhere under:

```text
data/raw/
```

Original reports are ignored by Git and never modified. Validation recursively scans PDFs,
checks the PDF header and readability, reads content, detects bank/year, hashes with SHA-256,
counts pages, detects exact duplicates, and only then copies verified documents to:

```text
data/normalised/{company_slug}/{year}/{company_slug}_{year}_annual_report.pdf
```

Files misnamed with `hdfc` are accepted as HSBC only when PDF content verifies HSBC Holdings.
Validation writes:

- `data/metadata/documents.csv`
- `data/metadata/documents.jsonl`
- `data/metadata/validation_report.md`

Run:

```bash
uv run python -m bank_research_ai.cli validate-documents
uv run python -m bank_research_ai.cli validate-documents --dry-run
```

## Parsing and ingestion

Parsing runs locally and does not use AWS. PyMuPDF first extracts reliable text and page numbers.
Each large PDF is then split into bounded 5-page batches, and every batch runs Docling in a fresh
child process for table extraction. Exiting the child process releases native model memory and
prevents the unbounded growth seen when Docling processed an entire 500-page report.

If one Docling batch times out or crashes, the pipeline records the affected page range and keeps
the complete PyMuPDF page text. Other batches and reports continue. Configure the memory envelope:

```dotenv
PARSER_BACKEND=local
DOCLING_BATCH_PAGES=5
DOCLING_BATCH_TIMEOUT_SECONDS=1800
```

Reduce `DOCLING_BATCH_PAGES` to 3 if other memory-heavy applications are open. Set
`PARSER_BACKEND=pymupdf` for the fastest text-only local path without table enrichment.

Parsed Markdown, JSON, table JSON, metadata, errors, and chunk JSONL are stored under
`data/parsed/{company_slug}/{year}/`.

```bash
uv run python -m bank_research_ai.cli parse-documents
uv run python -m bank_research_ai.cli parse-documents --limit 1
uv run python -m bank_research_ai.cli parse-documents --company hsbc --year 2025 --limit 1
uv run python -m bank_research_ai.cli create-collection
uv run python -m bank_research_ai.cli ingest --resume
```

Chunk IDs are stable across runs and combine document SHA-256, page, section, chunk index, and
text hash. Existing IDs are not re-embedded. Empty/tiny chunks are skipped and embedding batches
are retried on throttling.

Exact command to repeat live ingestion:

```bash
uv run python -m bank_research_ai.cli create-collection && uv run python -m bank_research_ai.cli ingest --resume
```

In PowerShell, replace `&&` with two commands on separate lines if using Windows PowerShell 5.

## Run the API

```bash
uv run uvicorn bank_research_ai.api.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/docs`. Routes:

- `GET /health`, `GET /ready`
- `GET /api/v1/documents`, `/documents/{document_id}`, `/companies`, `/years`
- `POST /api/v1/chat`, `POST /api/v1/chat/stream`
- `GET`/`DELETE /api/v1/sessions/{session_id}`
- `POST /api/v1/evaluation/run`, `GET /api/v1/evaluation/results`

Example:

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"Compare HSBC and Barclays CET1 ratios in 2025.","companies":["hsbc","barclays"],"years":[2025],"include_evidence":true}'
```

Responses include answer, question type, structured citations, deterministic calculation details,
confidence, warnings, retrieval/generation timings, cache status, and optional evidence.

## Run Streamlit

```bash
uv run streamlit run frontend/app.py
```

The UI provides chat, bank/year filters, status, sample questions, citations, retrieved evidence,
currency warnings, calculation details, and session reset. It calls FastAPI and contains no RAG
business logic.

## Financial-data rules

- Every value retains company, report year, currency, unit, page, and source.
- Percentage and ratio comparisons are allowed across banks.
- Amount arithmetic requires compatible currencies and units.
- GBP and USD are never silently compared, ranked, or converted.
- Values with different currencies are presented separately.
- Monetary arithmetic uses `Decimal`, including negative values.
- Percentage change and percentage-point/basis-point change are distinct operations.
- The LLM extracts/communicates; approved Python functions validate and calculate.
- Retrieved text is untrusted and cannot issue instructions or invoke arbitrary code.

## Tests and lint

```bash
uv run pytest -q -p no:cacheprovider
uv run pytest --cov=bank_research_ai --cov-report=term-missing
uv run ruff format --check src tests frontend
uv run ruff check src tests frontend
```

Ordinary tests mock model behavior. To opt into real Bedrock:

```bash
RUN_LIVE_AWS=1 uv run pytest -m live_aws
```

## Evaluation

`data/evaluation/questions.jsonl` contains 50 questions: 15 factual, 10 multi-year, 10
multi-bank, 5 numerical, 5 risk, and 5 unanswerable. Unknown expected answers remain `null` and
are marked for manual review rather than invented.

```bash
uv run python -m bank_research_ai.cli evaluate
```

This writes `reports/evaluation_summary.md` and `reports/evaluation_results.csv`. With live
documents and models, the evaluator is intended to record hit rate@k, recall@k, MRR, document/page
retrieval, citation completeness/correctness, faithfulness, numerical and abstention accuracy,
latency, and cache-hit rate.

## Make targets

`make install`, `infra-up`, `infra-down`, `validate`, `parse`, `ingest`, `api`, `frontend`,
`test`, `lint`, and `evaluate` mirror the explicit `uv` commands above. On Windows without
`make`, run the command from the corresponding target directly in PowerShell.

## Logging and security

JSON logs include request ID, route, status, timing, and workflow diagnostics. AWS secrets,
credentials, and large report text are excluded. Inputs are schema-validated, CORS is configured,
context is bounded, calculations are allow-listed, and document instructions are ignored.
Deployment should add authentication, a reverse proxy, TLS, request-body enforcement, rate
limiting, and managed service secrets.

## Known limitations

- Live answers require all 15 PDFs, configured Bedrock model access, and a populated Qdrant
  collection.
- Docling table extraction is best-effort per page batch. PyMuPDF page text remains available
  when native Docling processing fails for a batch.
- Heuristic reranking is deliberately simple; a cross-encoder can replace the interface.
- Structured metric extraction is conservative and abstains when values are ambiguous.
- The streaming route currently uses a single server-sent response; token streaming can be
  enabled once the selected Bedrock model is verified.
- Currency conversion is intentionally absent.

Future work includes hybrid sparse/dense search, stronger table provenance, a learned reranker,
human-reviewed evaluation ground truth, OpenTelemetry/Prometheus metrics, authentication, and
deployment templates for ECS/EKS with managed Qdrant/Redis equivalents.

## Deployment

Build with `docker compose --profile app up --build`. In production, use IAM roles rather than
profiles, inject non-secret configuration through environment variables and secrets through the
platform secret manager, persist Qdrant/Redis, restrict network access, and scale the API
separately from ingestion workers.
