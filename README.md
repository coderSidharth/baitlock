# Baitlock

Baitlock combines a browser extension, web dashboard, and API for phishing URL checks and rule-based transaction screening. URL checks combine personal overrides, deterministic rules, a trained classifier, and bundled domain reputation. Page-content analysis and chat optionally use Ollama or Groq.

Higher scores mean safer results. Scores are estimates: false positives and missed threats are possible. Transaction screening is a demonstration, not payment authorization.

## Architecture

| Directory | Responsibility |
| --- | --- |
| [`client/`](client/) | Next.js 16 / React 19 dashboard: scans, events, overrides, profile, and chat |
| [`server/`](server/) | FastAPI API, SQLAlchemy persistence, Alembic migrations, detection, and authentication |
| [`extension/`](extension/) | Chrome Manifest V3 navigation checks, warning screens, and manual scans |
| [`scripts/`](scripts/) | Extension packaging, isolated demo setup, and live API checks |
| [`tests/`](tests/), [`server/tests/`](server/tests/) | Extension, presentation, packaging, API, security, model, and migration tests |

The dashboard and extension call `/api/v1`. SQLite is the default database; PostgreSQL is supported. Personal overrides take priority, with blocklist matches checked first. Community votes are advisory. Quick scans skip destination fetching and LLM calls; deep scans may fetch public page content and send an excerpt to an AI provider.

## Requirements

- Node.js 22 and npm, matching CI, containers, and demo launchers.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) and Python 3.12, which uv can install. `server/.python-version` selects 3.12; newer Python versions are permitted by metadata but not exercised by CI.
- Chrome 111+ for the optional extension.
- Internet for dependency installation, dataset downloads, and Groq. Quick URL checks use bundled assets and need no AI account.

Use the committed npm and uv lockfiles for repeatable dependency installs.

## Local setup

Start the API:

```bash
git clone https://github.com/coderSidharth/baitlock.git
cd baitlock/server
cp .env.example .env
uv sync --frozen
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Set a private, stable `SECRET_KEY` in `server/.env`. Generate one from `server/` with `uv run python -c "import secrets; print(secrets.token_urlsafe(64))"`. Without one, development uses a temporary key and sessions reset on restart. Ollama is the default AI provider; Groq needs your own `GROQ_API_KEY`. AI configuration is optional for URL checks, and content analysis can fall back between configured providers.

In a second terminal, from the repository root:

```bash
cd client
cp .env.example .env.local
npm ci
npm run dev -- --hostname 127.0.0.1
```

On Windows PowerShell, replace `cp` with `Copy-Item`. Open [the dashboard](http://localhost:3000), create an account, and sign in. `NEXT_PUBLIC_API_URL` defaults to `http://localhost:8000`: use an API **origin without `/api/v1`**. This is public browser configuration and must contain no secrets. API reference: [Swagger UI](http://localhost:8000/docs).

Check a URL without opening the destination:

```bash
curl http://localhost:8000/api/v1/phishing/check \
  -H 'Content-Type: application/json' \
  -d '{"url":"https://example.com","fast_mode":true}'
```

Anonymous checks are supported; account features and personal overrides require a bearer token. Use safe examples or reserved `.invalid` domains for demonstrations.

### Browser extension

1. Open `chrome://extensions`, enable **Developer mode**, and choose **Load unpacked**.
2. Select this repository's `extension/` directory and pin Baitlock.
3. Sign in through its popup, or sign in again in the dashboard to sync the validated session.

The unpacked extension and checked-in download target localhost. Automatic checks use the fast API path; manual scans may send visible page text. Failed scans hold the destination and offer an explicit continue action. Navigation interception does not guarantee that no destination network activity occurs first.

### Isolated demo

On macOS, run `./present.sh` or double-click `Demo.command`; on Windows, double-click `Demo.cmd`. Rehearse with `./present.sh --check` or `.\Demo.cmd --check`. The launchers build the dashboard, migrate a separate database, verify readiness, and prepare sample activity.

Generated credentials are printed locally and saved with demo data in ignored `.demo/`; keep it private. Existing demo activity is retained, and regular `server/events.db` is not used. See [`DEMO.txt`](DEMO.txt) and the [Windows guide](START%20HERE%20-%20Windows.txt).

## Model and datasets

No dataset download or retraining is needed to run Baitlock. Retain these assets:

| Asset | Purpose |
| --- | --- |
| `server/app/features/phishing/phishing_url_model.pkl` | Shipped v2.1.0 HistGradientBoosting classifier; removal triggers degraded fallback scoring |
| `server/app/features/phishing/model_card.json` | Model schema, provenance, evaluation, and limitations |
| `server/app/features/phishing/data/popular_domains.txt` | Offline domain reputation |
| `server/data/phishtank_sample.csv` | Input to the dataset builder, not the full training dataset |
| `server/app/features/phishing/reference_urls.py` | Curated evaluation URLs and fallback training |

The [model card](server/app/features/phishing/model_card.json) records 35,151 held-out URLs grouped by registered domain: ROC-AUC **0.9159**, PR-AUC **0.9435**, and precision/recall **95.83% / 68.11%** at model probability ≥ 0.75 (false-positive rate **3.95%**). These are historical offline metrics, not current real-world accuracy or the combined service's decision threshold. Malicious pages on reputable hosting platforms are difficult to identify from URL features alone.

From `server/`, rebuild and retrain with:

```bash
uv run python scripts/build_dataset.py --raw-dir /tmp/baitlock-raw
uv run python train.py --compare
```

Choose an absolute raw-data directory outside the repository, including a suitable path on Windows. Generated `server/data/training/urls.csv` and `dataset_stats.json` are ignored. The builder regenerates the reputation list; training replaces the model and model card. Review replacements before committing and re-sign trusted artifacts for production.

Sources include Phishing.Database, PhishTank snapshots, the faizann24 dataset, ISCX benign URLs, and Cisco Umbrella rankings. Sampling uses a fixed seed, but upstream feeds change: exact reproduction requires identical raw inputs and locked dependencies. The model card records input hashes. Treat dataset URLs as potentially malicious strings and review source redistribution terms.

## Production

Back up existing databases before migrations. Configure [`server/.env.example`](server/.env.example) as a private `server/.env`:

| Setting | Requirement |
| --- | --- |
| `ENVIRONMENT=production` | Rejects placeholder/short JWT secrets and wildcard CORS |
| `SECRET_KEY` | Stable random secret of at least 32 characters, shared across workers |
| `MODEL_HMAC_KEY` | Separate private key for trusted model signing and verification |
| `ALLOWED_ORIGINS` | Explicit HTTPS dashboard origins |
| `DATABASE_URL` | SQLite for a local single instance, or `postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require` |
| `LLM_PROVIDER`, `OLLAMA_*`, `GROQ_*` | Optional AI configuration; containerized Ollama clients need a reachable provider address |

URL-encode database credentials. From `server/`, with the deployment's model key configured in a trusted build environment:

```bash
uv run python -m app.features.phishing.phishing_ml --sign
uv run alembic upgrade head
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2 --proxy-headers
```

Deploy `.pkl.sig` alongside the model and give the API the same private key. Never sign untrusted models or sign automatically at server startup. Restricted pickle loading still requires trusted artifacts. Rotating the model key requires re-signing; rotating the JWT key invalidates tokens.

For a legacy populated database **without Alembic history**, inspect its schema against the repair migration before using `alembic stamp eeb12aaa3456` followed by `alembic upgrade head`. New databases and databases with recorded revisions use `upgrade head` directly. Never stamp arbitrary databases to bypass migrations. See [`AUDIT_RESOLUTION.md`](AUDIT_RESOLUTION.md).

Set the dashboard's API origin before `npm run build`, then use `npm run start` in `client/`. `NEXT_PUBLIC_API_URL` is embedded at build time; optional `BACKEND_INTERNAL_URL` controls server-side rewrites, not browser requests.

For containers, configure secrets and sign the model **before** `docker compose up --build`. Set `NEXT_PUBLIC_API_URL` in the Compose shell to the browser-reachable API origin. [`compose.yaml`](compose.yaml) binds ports to loopback and persists SQLite in a named volume. Put an HTTPS reverse proxy in front and preserve the volume to retain data.

Build an extension for your actual HTTPS origins before packaging the dashboard image:

```bash
python3 scripts/build_extension.py --production \
  --api https://api.example.com/api/v1 \
  --app https://app.example.com \
  --output client/public/baitlock-extension.zip
```

The builder aligns configuration, permissions, content-script matches, and connection policy. Unlike the dashboard setting, its API argument **includes `/api/v1`**. Keep the checked-in archive: dashboard download links use it.

Health endpoints: `/api/v1/live` checks process liveness; `/api/v1/ready` returns 503 if the database or shipped model is unavailable; `/api/v1/health` returns diagnostic status and can return HTTP 200 while degraded.

## Security and privacy limits

- Treat Baitlock as a prototype requiring deployment review. Use HTTPS, trusted proxy boundaries, and shared ingress rate, connection, and request-size limits. Application rate limits and AI concurrency are per worker. Registration lacks an application rate limit; public scans can store anonymous events, so operators need abuse controls and retention limits.
- Tokens expire after one hour by default and are validated against server sessions. Dashboard local storage and extension storage can expose them to compromised scripts or browser profiles. Password changes revoke sessions; sensitive profile changes and account deletion require the current password.
- Browsing URLs go to the configured API. Deep scans may contact destinations; excerpts and chat may reach Ollama or Groq, including fallback providers. Evaluate operators before submitting confidential content.
- Stored phishing events omit page text, URL credentials, query strings, fragments, and likely secret path segments. Redaction is heuristic and cannot identify all sensitive paths or free-text reasons. Local extension results contain full URLs; the 200-entry result map prunes old entries on writes, while separate latest-result fields can remain longer.
- Users can clear events/chat and delete account records. Operators control backups and access logs, which may retain copies. Avoid logging tokens, page bodies, and URL queries. See [`PRIVACY.md`](PRIVACY.md).
- Development skips model signatures unless configured; production verifies them. Missing artifacts can still activate fallback scoring, so gate traffic on readiness. Allow lists can bypass detection, reputation data can become stale, and synthetic fraud scoring is disabled by default and always disabled in production.

Keep secrets out of Git and browser configuration. Revoke or rotate any credential that was ever committed, even after deleting it; normal commits retain historical copies. History rewriting does not replace rotation.

## Verification

From the repository root:

```bash
uv sync --project server --frozen
uv run --project server pytest -q server/tests
python3 -m unittest discover -s tests -p 'test_*.py'
node --test tests/*.test.cjs
python3 scripts/build_extension.py --output /tmp/baitlock-extension-check.zip
cd client
npm ci
npm run lint
npx tsc --noEmit
npm run build
npm audit
```

Choose a suitable temporary archive path on Windows. CI also rehearses the Windows demo. Tests isolate databases and mock external AI/page fetching; they do not validate production load, every browser, or current model quality. Bundled local fonts avoid build-time Google Fonts requests.

## Documentation and licensing

[`DOCS.md`](DOCS.md) covers the API. [`AUDIT_REPORT.md`](AUDIT_REPORT.md), [`AUDIT_RESOLUTION.md`](AUDIT_RESOLUTION.md), [`INTEGRATION_RESULTS.md`](INTEGRATION_RESULTS.md), and [`FEATURE_TEST_REPORT.md`](FEATURE_TEST_REPORT.md) preserve earlier findings and dated evidence. [`STORE_LISTING.md`](STORE_LISTING.md) contains draft submission materials requiring operator-specific privacy/contact details.

There is no top-level application license in this repository; this README grants no additional permissions. Preserve the [bundled font licenses](client/app/fonts/) and review upstream dependency and dataset terms before redistribution.
