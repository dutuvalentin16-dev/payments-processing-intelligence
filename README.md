# Payments Processing & Intelligence

Independent FinTech engineering and business analytics demonstration. A Java 17 payment lifecycle simulator produces deterministic synthetic transactions, an independent Python/SQLite pipeline replays events and reconciles expected settlement with a synthetic statement, and a responsive reporting workspace explores outcomes. **No real payments, card data, customer information or financial accounts.**

[Architecture](ARCHITECTURE.md) · [Live dashboard (after Pages deployment)](https://dutuvalentin16-dev.github.io/payments-processing-intelligence/) · [Dashboard screenshots (after deployment)](https://dutuvalentin16-dev.github.io/payments-processing-intelligence/screenshots/desktop-light.png)

## Business questions

- How many attempts are authorized and captured, and how does performance differ by merchant and channel?
- What net amount remains after refunds and chargebacks? What amount remains unsettled?
- Which statement records are missing, mismatched, duplicated or orphaned?
- Can independently replayed lifecycle events reproduce every payment state and amount?
- Does the expected-settlement double-entry journal balance to the unsettled amount?

## Synthetic dataset

Q1 2026: 1,800 attempts, 1,653 authorizations, 1,592 captured payments, 5,129 lifecycle events, six fictional merchants and three channels. Gross captured volume is EUR 382,641.49; expected settled amount EUR 349,119.41; 35 deliberate reconciliation exceptions. These are synthetic fixture outputs, not business achievements. Every monetary operation uses integer EUR cents. No card numbers, CVVs, account credentials or customer identifiers are generated.

## Architecture

```mermaid
flowchart LR
    A[Java lifecycle and idempotency] --> B[Synthetic payment and event CSV]
    A --> C[Simulated settlement statement]
    B --> D[Python independent event replay]
    D --> E[SQLite facts and journal]
    C --> F[Settlement reconciliation]
    E --> F
    F --> G[Canonical snapshot]
    G --> H[Static dashboard and CSV]
    G --> I[Read-only reporting API]
    J[Java, Python, Chromium and Docker CI] --> K[GitHub Pages]
    H --> K
```

## Run locally

Requires a JDK 17+ (`java`, `javac`) and Python 3.11+. The Java simulator and reference pipeline have no third-party dependencies. From the repository root:

```bash
mkdir -p build/classes
javac --release 17 -d build/classes engine/src/*.java engine/test/*.java
java -cp build/classes EngineTest
python -m payments.pipeline
python -m http.server 8000 --directory docs
```

Open `http://localhost:8000` or `docs/index.html`. Seven views include overview, transactions, merchant analytics, reconciliation, ledger, data quality and metric definitions. Merchant and month filters scope the KPIs and records; ledger and guide views are global. Reconciliation exports follow filters. Orphan statement records appear only in the full unfiltered scope. The eight browser checks verify the complete snapshot before rendering. The interface uses the same enterprise design across themes and viewports; optional Google Fonts fall back to system fonts.

## API and Docker

```bash
pip install -r requirements-dev.txt
uvicorn payments.api:app --host 127.0.0.1 --port 8000
```

Open `/docs` for OpenAPI. Read-only endpoints: `/health`, `/v1/summary`, `/v1/payments?merchant=Atlas%20Market&month=2026-01&limit=20`, `/v1/reconciliation?exceptions_only=true`, `/v1/ledger`. The API independently regenerates the canonical synthetic data on first report request. No endpoint can initiate payments or ingest real records.

```bash
docker build -t payments-demo .
docker run --rm -p 127.0.0.1:8000:8000 payments-demo
```

## Test and release

```bash
python -m unittest discover -s tests -v
python -m payments.pipeline
python -m playwright install chromium
python tests/browser_smoke.py
```

Java tests exercise 24 assertions, including replay conflicts, invalid transitions, partial capture, multiple refunds and settlement bounds. The 36 Python/API tests cover cross-engine event replay, source totals, settlement classifications, journal balances, tamper rejection, canonical export and API filters. Chromium acceptance exercises both themes, desktop/mobile navigation, merchant/month filtering, transaction search, pagination, reconciliation and CSV downloads. CI is configured to repeat the checks, build and smoke-test the Docker API, regenerate screenshots and publish the verified static dashboard. On a new repository, set Pages source to GitHub Actions. Local Docker execution is not required for the Java/Python tests.

## Limits

This is not a production payment processor, gateway, banking ledger or PCI-compliant system. Idempotency and state exist in one in-memory Java engine instance; there is no distributed durability or concurrent-service guarantee. A single capture (possibly partial) is modeled. Refunds and chargebacks are deliberately simplified to pre-settlement adjustments. No actual bank settlement, scheme deadlines, fees, FX, asynchronous webhook ingestion, real payment methods, authentication or card-network integration is implemented. The statement is generated with deliberate perturbations; controls are examples, not evidence of fraud. The Java core uses the JDK rather than Spring Boot; FastAPI is the reporting interface. SQLite is the reference analytics database, not PostgreSQL. All public outputs are canonical synthetic data; external data is not accepted by the public renderer.
