# Production-style deployment checklist

## Current capabilities

- [x] FastAPI API with `/health` and dependency-aware `/ready` endpoints
- [x] Streamlit frontend calling FastAPI over HTTP
- [x] Structured JSON request logging with request IDs
- [x] Qdrant vector retrieval and Redis cache/session storage
- [x] Bedrock clients support the standard AWS credential-provider chain
- [x] Local Docker Compose services and persistent Qdrant/Redis volumes
- [x] Mocked test suite and Ruff configuration

## Missing requirements

- [ ] Production settings validation and safe production example
- [ ] Shared API-key protection for non-health API routes
- [ ] Request IDs in all response headers and safe JSON error bodies
- [ ] Non-root, production Docker images and restricted build context
- [ ] Production Compose with loopback-only application ports
- [ ] Host Nginx reverse proxy configuration with WebSocket/SSE support
- [ ] EC2, IAM role, Cloudflare DNS, Certbot, and scheduling instructions
- [ ] CI for tests, Ruff, image builds, and Compose validation
- [ ] Focused deployment tests and end-to-end local verification

## Files to create

- `.env.production.example`
- `.dockerignore`
- `compose.production.yml`
- `frontend/Dockerfile`
- `deployment/nginx/bankresearch.conf`
- `deployment/aws/bedrock-iam-policy.example.json`
- `docs/aws-ec2-deployment.md`
- `.github/workflows/ci.yml`
- focused deployment test modules

## Files to modify

- `src/bank_research_ai/config.py`
- `src/bank_research_ai/api/dependencies.py`
- `src/bank_research_ai/api/main.py`
- protected FastAPI route modules
- `frontend/app.py`
- root `Dockerfile`
- `.gitignore`
- `README.md`

## Completion checks

- [ ] Existing and focused tests pass without live AWS/Qdrant/Redis
- [ ] Ruff formatting and lint checks pass
- [ ] Production Compose configuration validates
- [ ] API and frontend Docker images build
- [ ] Local stack health and authentication checks pass where supported
- [ ] Nginx configuration is documented for validation on Ubuntu EC2
