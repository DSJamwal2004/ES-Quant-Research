# DEPLOYMENT.md

**Status:** deployment-ready configuration. **Not deployed:** that requires owner approval and accounts, and no paid infrastructure was provisioned.

## Topology

| Component | Recommended host | Why |
|---|---|---|
| Next.js frontend (narrative + `/lab`) | Vercel (existing project) or any Node 20+ host | The narrative is static. `/engine/*` is a small server route. |
| Research API (`Dockerfile.api`) | Container host with a **persistent volume**: Fly.io, Railway, Render, or a small VM | Python/scikit-learn CPU work. SQLite needs durable disk. |
| Database | SQLite file on that volume (`ES_RESEARCH_DB=/var/lib/es-research/research.db`) | Single-researcher workload (ADR-004). |
| Licensed market data | Mounted volume at `/app/data/private` | Never baked into images or committed. |

There is no GPU requirement. 1 vCPU / 1 GB RAM is sufficient for daily-bar research.

## Steps

1. **API image**
   ```bash
   docker build -f Dockerfile.api -t es-research-api .
   docker run -p 8000:8000 \
     -e RESEARCH_API_TOKEN=<long-random> \
     -e RESEARCH_API_CORS=https://<your-frontend-domain> \
     -v es-research-db:/var/lib/es-research \
     -v /secure/es-data:/app/data/private \
     es-research-api
   ```
   The health check is `GET /api/health` (it is also the Docker `HEALTHCHECK`). Migrations apply automatically on start-up.
2. **Frontend env** (Vercel project settings, server-side only):
   - `RESEARCH_API_URL=https://<api-host>`
   - `RESEARCH_API_TOKEN=<same token>`
   - `RESEARCH_LAB_READONLY=1` for a public demo. Visitors can browse stored experiments but cannot run or delete.
3. **Build:** `npm ci && npm run build`. CI (`.github/workflows/ci.yml`) runs pytest, typecheck, lint and build on every PR.
4. **Import real data on the server:**
   ```bash
   python -m src.data.registry import /app/data/private/es_daily.csv --id es-daily-firstrate \
     --name "ES continuous daily (FirstRate, ratio-adjusted)" --provider "FirstRate Data" --adjustment ratio
   ```

## Security checklist

- [x] Writes require a bearer token when `RESEARCH_API_TOKEN` is set. The token stays server-side (the proxy adds it).
- [x] CORS allow-list. Pydantic bounds on every input. Dataset IDs regex-validated. The proxy rejects path traversal.
- [x] Per-client rate limit on experiment runs.
- [x] Container runs as a non-root user. No secrets in the image. Vendor data is mounted, not copied.
- [ ] **Public deployment of the lab:** the token protects the API, but anyone who can reach the Next.js app can use the proxy. Use `RESEARCH_LAB_READONLY=1` or put the frontend behind authentication (for example Vercel Deployment Protection) before exposing it.
- [ ] Multi-user isolation is not implemented (single-researcher design).

## Backup and recovery

- **SQLite:** use `sqlite3 research.db ".backup research-$(date +%F).db"` on a schedule, or volume snapshots. WAL mode makes online backup safe.
- **Market data:** keep the original vendor files plus `*.provenance.json`. The registry stores SHA-256 hashes, so a restored file is verified before any run.

## Monitoring

The API emits structured JSON logs (`LOG_LEVEL`). Use the host's log drain and health-check alerting. Request timing is recorded per experiment (`duration_ms`).
