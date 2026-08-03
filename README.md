# BankResearch AI

BankResearch AI is a finance-focused Retrieval-Augmented Generation (RAG) application for
annual reports from Barclays, HSBC Holdings, Lloyds Banking Group, NatWest Group, and Standard
Chartered for 2023–2025. It validates and normalises source documents, preserves page-level
provenance, retrieves filtered evidence from Qdrant, applies a small set of deterministic
financial calculations, and generates answers with Amazon Bedrock.

The repository does not include the source PDFs. Live parsing, ingestion, and answering require
you to supply the reports and configure the external services described below. The normal test
suite uses mocks or in-memory substitutes and does not require AWS, Qdrant, or Redis.

## Architecture

```mermaid
flowchart LR
    PDF["Annual-report PDFs"] --> REG["Validation and registry"]
    REG --> PARSE["Batched local Docling<br/>with PyMuPDF page text"]
    PARSE --> CHUNK["Page and table-aware chunks"]
    CHUNK --> EMB["Bedrock embeddings"]
    EMB --> Q["Qdrant"]
    UI["Streamlit"] --> API["FastAPI"]
    API --> CACHE["Redis answer cache and session log"]
    API --> GRAPH["Bounded LangGraph workflow"]
    GRAPH --> RET["Filtered retrieval and optional reranking"]
    RET --> Q
    GRAPH --> CALC["Allow-listed Decimal calculations"]
    GRAPH --> CHAT["Bedrock chat"]
    CHAT --> CITE["Citation provenance checks"]
```

The graph classifies the question, extracts deterministic company/year/metric filters, retrieves
evidence, retries retrieval at most twice when the requested filters are not covered, optionally
calculates from an unambiguous pair of extracted values, generates an answer, and validates
citation provenance. It is a bounded workflow, not an open-ended autonomous agent.

## Supported reports

| Company | Slug | Expected primary currency | Supported years |
|---|---|---|---|
| Barclays | `barclays` | GBP | 2023–2025 |
| HSBC Holdings | `hsbc` | USD | 2023–2025 |
| Lloyds Banking Group | `lloyds` | GBP | 2023–2025 |
| NatWest Group | `natwest` | GBP | 2023–2025 |
| Standard Chartered | `standard_chartered` | USD | 2023–2025 |

The expected currency is a company-level hint. Currency and unit hints are also extracted from
each chunk; they are not inferred solely from the company default.

## Technology

- Python 3.12 and `uv`
- LangChain and LangGraph
- Amazon Bedrock chat and embedding models
- Qdrant vector search and Redis caching
- FastAPI and Streamlit
- Docling and PyMuPDF
- Pydantic Settings, boto3, pytest, Ruff, and Docker Compose

## Prerequisites

- Git
- `uv`
- Docker with Docker Compose for local Qdrant and Redis
- An AWS account with access to the selected Bedrock models for live ingestion and answers
- Annual-report PDFs for the banks and years you want to query

## Installation

The project requires Python 3.12 (`>=3.12,<3.13`). `uv` can provision the compatible interpreter.

macOS/Linux:

```bash
uv sync --all-groups
cp .env.example .env
```

PowerShell:

```powershell
uv sync --all-groups
Copy-Item .env.example .env
```

Confirm that the CLI is available:

```bash
uv run python -m bank_research_ai.cli --help
```

The installed console-script equivalent is `uv run bank-research-ai --help`.

## Configuration

Configuration is loaded from environment variables and `.env` through `pydantic-settings`.
Start from `.env.example` and adjust at least the AWS profile/model IDs for live use.

| Setting | Default/example | Purpose |
|---|---|---|
| `AWS_REGION` | `eu-west-2` | Bedrock region |
| `AWS_PROFILE` | `finance-rag` | Local named profile; set blank when using another credential provider |
| `BEDROCK_CHAT_MODEL_ID` | blank | Required for live answer generation and `check-bedrock` |
| `BEDROCK_EMBEDDING_MODEL_ID` | blank | Required to create and populate the Qdrant collection |
| `PARSER_BACKEND` | `local` | `local` for batched Docling plus PyMuPDF, or `pymupdf` for text only |
| `DOCLING_BATCH_PAGES` | `5` | Pages passed to each isolated Docling worker |
| `DOCLING_BATCH_TIMEOUT_SECONDS` | `1800` | Timeout for one Docling batch |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant HTTP endpoint |
| `QDRANT_API_KEY` | blank | Optional Qdrant API key |
| `QDRANT_COLLECTION` | `bank_annual_reports` | Collection name |
| `REDIS_URL` | `redis://localhost:6379/0` | Redis connection URL |
| `TOP_K` | `12` | Initial vector-search result count |
| `FINAL_CONTEXT_CHUNKS` | `6` | Maximum de-duplicated chunks sent to generation |
| `CHUNK_SIZE_TOKENS` | `700` | Approximate chunk size |
| `CHUNK_OVERLAP_TOKENS` | `100` | Approximate overlap between narrative chunks |
| `CACHE_TTL_SECONDS` | `3600` | TTL used by both answer cache and session records |
| `BEDROCK_MAX_TOKENS` | `1500` | Chat response limit |
| `BEDROCK_TEMPERATURE` | `0.1` | Chat temperature |
| `MIN_RETRIEVAL_SCORE` | `0.35` | Minimum accepted vector score |
| `ENABLE_RERANKING` | `false` | Enables the local heuristic reranker |
| `CORS_ORIGINS` | `["http://localhost:8501"]` | JSON list of allowed browser origins |

`ENABLE_STREAMING` and `MAX_UPLOAD_SIZE_MB` are present in the settings model but are not
currently applied: the SSE route always exists, emits one complete event, and there is no upload
endpoint yet.

Do not store AWS access keys, GitHub tokens, or other credentials in `.env`. The file is ignored
by Git; `.env.example` is intentionally safe to commit.

## AWS Bedrock

Set `AWS_REGION`, `AWS_PROFILE`, `BEDROCK_CHAT_MODEL_ID`, and
`BEDROCK_EMBEDDING_MODEL_ID` in `.env`. For local development, use a named AWS profile. In a
deployed workload, prefer an IAM role or workload identity.

Check chat-model connectivity:

```bash
uv run python -m bank_research_ai.cli check-bedrock
```

This command invokes only the configured chat model. The embedding model is exercised when
`create-collection` probes its output dimension and when `ingest` embeds chunks. Connectivity
errors distinguish missing credentials, access denial, model/region validation failures, and
throttling.

## Start Qdrant and Redis

```bash
docker compose up -d qdrant redis
```

Local ports are:

- Qdrant HTTP: `6333`
- Qdrant gRPC: `6334`
- Redis: `6379`

Both services use persistent named volumes. Redis failures degrade caching and session storage
without preventing a non-cached answer. Qdrant and valid Bedrock configuration are required for
live retrieval.

`GET /health` is a process liveness check. `GET /ready` checks Redis, Qdrant connectivity, and
whether both model IDs are configured; it does not make a live Bedrock request.

## Validate documents

Place PDFs anywhere below:

```text
data/raw/
```

Validation recursively discovers `*.pdf`, verifies the PDF header and readability, reads a
preview, detects the supported company and report year, computes SHA-256, counts pages, and marks
exact duplicates. Content-verified documents are copied without modifying the originals to:

```text
data/normalised/{company_slug}/{year}/{company_slug}_{year}_annual_report.pdf
```

Run validation:

```bash
uv run python -m bank_research_ai.cli validate-documents
```

Validation writes or refreshes:

- `data/metadata/documents.csv`
- `data/metadata/documents.jsonl`
- `data/metadata/validation_report.md`

Dry-run mode does not copy PDFs into `data/normalised`, but it still refreshes those metadata
files and marks the report as a dry run:

```bash
uv run python -m bank_research_ai.cli validate-documents --dry-run
```

A filename containing `hdfc` is treated as a potentially misnamed HSBC report only when the PDF
content independently verifies HSBC Holdings.

## Parse and chunk documents

The `local` parser first extracts page-oriented text with PyMuPDF. It then splits each report into
bounded PDF batches and runs every Docling batch in a fresh child process for table enrichment.
When one batch times out or fails, its error is recorded and the corresponding PyMuPDF page text
is retained; remaining batches continue.

Use `PARSER_BACKEND=pymupdf` for the faster text-only path. With the default local parser, reduce
`DOCLING_BATCH_PAGES` if the machine has limited available memory.

Examples:

```bash
uv run python -m bank_research_ai.cli parse-documents
uv run python -m bank_research_ai.cli parse-documents --limit 1
uv run python -m bank_research_ai.cli parse-documents --company hsbc --year 2025 --limit 1
uv run python -m bank_research_ai.cli parse-documents --force
```

`--company` and `--year` may be repeated. Completed reports are skipped unless `--force` is used.
Artifacts are written under `data/parsed/{company_slug}/{year}/`:

- `document.json` and `document.md`
- `tables.json`
- `parsing_metadata.json`
- `parsing_errors.json`
- `chunks.jsonl`

Chunk IDs are deterministic UUIDs derived from document SHA-256, page, section, chunk index, and
text hash. Narrative chunks shorter than 20 characters are skipped; recognised Markdown tables
are kept atomic.

## Create and populate Qdrant

Creating the collection makes a live embedding request to determine the vector dimension:

```bash
uv run python -m bank_research_ai.cli create-collection
uv run python -m bank_research_ai.cli collection-status
uv run python -m bank_research_ai.cli ingest
```

Ingestion reads every `data/parsed/**/chunks.jsonl`, checks stable IDs already present in Qdrant,
and embeds only missing chunks. This existence check is always enabled; `--resume` is retained as
a compatibility option. `--force` does not overwrite points or recreate the collection.

```bash
uv run python -m bank_research_ai.cli ingest --limit 100
```

Embedding requests are retried for selected transient Bedrock errors. Ingestion reports
`discovered`, `inserted`, and `failures`; inspect a non-zero failure count before continuing.

Collection deletion is deliberately explicit:

```bash
uv run python -m bank_research_ai.cli clear-collection --confirm
```

The application does not automatically delete or recreate an existing collection.

## CLI reference

| Command | Implemented behavior |
|---|---|
| `validate-documents` | Discover, validate, register, and optionally normalise PDFs |
| `parse-documents` | Parse validated documents and create chunk artifacts |
| `create-collection` | Probe embedding dimension and create Qdrant indexes if absent |
| `collection-status` | Show collection existence, point count, and status |
| `ingest` | Embed and insert stable chunk IDs not already present |
| `clear-collection --confirm` | Delete the configured Qdrant collection |
| `check-bedrock` | Invoke the configured Bedrock chat model |
| `ask QUESTION` | Run one live workflow question and print only the generated answer |
| `evaluate` | Validate/scaffold the evaluation dataset; it does not run live RAG metrics |
| `run-all` | Run document validation and parsing, then stop before collection creation/ingestion |

Display command-specific options with:

```bash
uv run python -m bank_research_ai.cli COMMAND --help
```

## Run the API

```bash
uv run uvicorn bank_research_ai.api.main:app --reload --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000/docs` for the generated OpenAPI interface.

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/health` | Process liveness |
| `GET` | `/ready` | Redis, Qdrant, and model-ID readiness |
| `GET` | `/api/v1/documents` | Registered document catalogue |
| `GET` | `/api/v1/documents/{document_id}` | One registered document |
| `GET` | `/api/v1/companies` | Supported companies |
| `GET` | `/api/v1/years` | Supported report years |
| `POST` | `/api/v1/chat` | Generate one answer |
| `POST` | `/api/v1/chat/stream` | Return one complete answer as an SSE event |
| `GET` | `/api/v1/sessions/{session_id}` | Read stored question/answer pairs |
| `DELETE` | `/api/v1/sessions/{session_id}` | Delete a session record |
| `POST` | `/api/v1/evaluation/run` | Regenerate manual-review evaluation artifacts |
| `GET` | `/api/v1/evaluation/results` | Read the latest evaluation summary/path |

Bash/curl example:

```bash
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"question":"Compare HSBC and Barclays CET1 ratios in 2025.","companies":["hsbc","barclays"],"years":[2025],"include_evidence":true}'
```

PowerShell example:

```powershell
$body = @{
    question = "Compare HSBC and Barclays CET1 ratios in 2025."
    companies = @("hsbc", "barclays")
    years = @(2025)
    include_evidence = $true
} | ConvertTo-Json

Invoke-RestMethod `
    -Method Post `
    -Uri "http://localhost:8000/api/v1/chat" `
    -ContentType "application/json" `
    -Body $body
```

Chat responses contain the answer, classified question type, structured citations, optional
calculation details, confidence, warnings, retrieval/generation timings, cache status, and
optional retrieved evidence.

Sessions are TTL-backed logs of question/answer pairs when the client supplies `session_id`.
Stored history is not currently injected into later prompts, so each question is answered
independently.

## Run Streamlit

Start the API first, then run:

```bash
uv run streamlit run frontend/app.py
```

The UI calls FastAPI at `http://localhost:8000` by default. It provides company/year filters,
sample questions, local chat display, calculation details, warnings, retrieved evidence, and a
session reset action. All retrieval and generation logic remains in the API.

## Financial and citation controls

Implemented deterministic controls include:

- `Decimal` arithmetic for absolute change, percentage change, percentage-point change, and
  basis-point change.
- Unit normalisation across units, thousands, millions, and billions.
- Rejection of cross-currency arithmetic and incompatible units.
- Rejection of percentage change when the old value is zero.
- Calculation only when the workflow extracts exactly two unambiguous company/year values.
- Stable provenance metadata for document, company, year, page, section, currency, and unit.
- Citation checks that ensure each returned citation points to a retrieved chunk with matching
  company, report year, and page range.

The answer prompt also requires the model to treat retrieved report text as untrusted data, avoid
outside knowledge and personalised investment advice, preserve currencies/units, and cite factual
claims. Citation validation currently checks provenance, not full semantic entailment of every
claim.

## Evaluation

`data/evaluation/questions.jsonl` contains 50 questions:

| Type | Count |
|---|---:|
| Factual lookup | 15 |
| Multi-year comparison | 10 |
| Multi-company comparison | 10 |
| Financial calculation | 5 |
| Risk analysis | 5 |
| Unsupported/out of scope | 5 |

All 50 expected answers are currently `null`. The implemented runner is intentionally a dataset
validation/manual-review scaffold; it does **not** invoke the RAG workflow or calculate live
retrieval/answer scores:

```bash
uv run python -m bank_research_ai.cli evaluate
uv run python -m bank_research_ai.cli evaluate --limit 10
```

It writes `reports/evaluation_summary.md` and `reports/evaluation_results.csv`. Rows are marked
`manual_review`, and metric columns remain blank. Standalone helper functions for hit rate,
recall@k, reciprocal rank, citation completeness, and numerical accuracy exist and are unit-tested,
but they are not yet wired into the runner.

## Tests and linting

The default suite uses mocked Bedrock behavior, in-memory Qdrant, and fake Redis:

```bash
uv run pytest -q -p no:cacheprovider
uv run pytest --cov=bank_research_ai --cov-report=term-missing
uv run ruff format --check src tests frontend
uv run ruff check src tests frontend
```

The only test requiring live AWS is opt-in.

macOS/Linux:

```bash
RUN_LIVE_AWS=1 uv run pytest -m live_aws
```

PowerShell:

```powershell
$env:RUN_LIVE_AWS = "1"
uv run pytest -m live_aws
```

The live test checks chat-model connectivity only.

## Make targets

The Makefile exposes `install`, `infra-up`, `infra-down`, `validate`, `parse`, `ingest`, `api`,
`frontend`, `test`, `lint`, and `evaluate`. On Windows without `make`, run the command from the
corresponding target directly in PowerShell.

## Docker Compose

For local development, the simplest flow is to run Qdrant and Redis in Docker and run the API and
Streamlit on the host:

```bash
docker compose up -d qdrant redis
```

The optional `app` profile also builds and starts the API and frontend:

```bash
docker compose --profile app up --build
```

Before using the full profile, change these `.env` values from host addresses to Compose service
names:

```dotenv
QDRANT_URL=http://qdrant:6333
REDIS_URL=redis://redis:6379/0
```

The Compose file does not mount a local AWS profile into the API container. Live Bedrock calls
therefore require credentials supplied by the deployment environment (preferably an IAM role or
workload identity) or an explicit credential-mount override managed outside the committed file.
Do not place long-lived AWS access keys in `.env`.

## Logging and deployment security

HTTP middleware emits JSON logs containing request ID, method, path, status, and duration. It does
not log request bodies or report context. Inputs are schema-validated, CORS origins are configured,
retrieved context is bounded, and arithmetic operations are allow-listed.

The API currently has no authentication, rate limiting, upload endpoint, TLS termination, or
request-body size middleware. A production deployment should add these at the application or
reverse-proxy/platform layer, store secrets in a managed secret store, restrict Qdrant/Redis
network access, and use IAM roles instead of local AWS profiles.

## Known limitations

- Full advertised coverage requires 15 annual reports, but the system can operate on any validated
  subset; answers are limited to the documents actually parsed and embedded.
- The default query classifier and metric extractor are deterministic and recognise a fixed set of
  bank aliases, years, and metrics.
- Calculation extraction is conservative and only operates on exactly two distinct source values.
- Citation validation verifies retrieved provenance but not complete claim-level entailment.
- Docling table extraction is best-effort per batch; PyMuPDF page text remains when a batch fails.
- Reranking is an optional heuristic and is disabled by default.
- The SSE endpoint emits one complete response rather than incremental model tokens.
- Session history is stored but is not conversational context.
- Evaluation currently produces manual-review scaffolding rather than live benchmark metrics.
- Currency conversion is intentionally absent.

Potential next steps include wiring the evaluation helpers into the live workflow, human-reviewed
ground truth, hybrid sparse/dense retrieval, stronger table and claim provenance, token streaming,
authentication, rate limiting, and deployment templates for managed infrastructure.
