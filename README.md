# TriggerAI Alert — Intelligent Event-Driven Workflow Automation

An AI-assisted portfolio MVP combining supervised event classification, Isolation Forest anomaly detection, five-minute event correlation, policy-constrained workflow selection and a durable local execution queue. Companion projects: [GuardMesh](https://github.com/CH-anvith/GuardMesh) and [TriageAI](https://github.com/CH-anvith/TriageAI).

Inspired by [Imran Mali's event-triggered-automation-agent](https://github.com/imranmali/event-triggered-automation-agent). This is an independently implemented local prototype, not a fork or reproduction of its production-oriented engine. No original benchmark numbers are claimed.

## Quick start

Python 3.11 or 3.12; no paid API key.

```bash
git clone https://github.com/CH-anvith/TriggerAI-Alert.git
cd TriggerAI-Alert
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m uvicorn api.main:app --host 127.0.0.1 --port 8002
```

Dashboard: http://localhost:8002 · Swagger: http://localhost:8002/docs · Health: http://localhost:8002/health. Alternative: docker compose up --build.

## Architecture

```mermaid
flowchart TD
 A[Authenticated webhook or API] --> B[Schema and duplicate check]
 B --> C[TF-IDF logistic regression]
 B --> D[Isolation Forest]
 C --> E[Event correlation and deterministic policy]
 D --> E
 E --> F[Persist event and immutable plan]
 F --> G{Review required?}
 G -->|Yes| H[Independent reviewer]
 G -->|No| I[Durable local queue]
 H -->|Approve| I
 H -->|Reject| J[Rejected]
 I --> K[Atomic local receipt and checkpoint]
 K -->|More steps| I
 K -->|Complete| L[Succeeded]
 K -->|Simulated failure| M[Retry or dead letter]
 M -->|Reviewer replay| I
```

## Demo

1. Use demo-producer to submit a fictional deployment, identity, inventory or availability event.
2. Resend the same event to see the duplicate response; no additional run is created. Conflicting payloads with the same source and event ID return 409.
3. For high-risk or unknown events, switch to demo-reviewer to approve or reject the run. Identity events always require review.
4. The asynchronous polling worker advances a local action receipt every quarter second when work is available. Inspect the run details and history.
5. Run python -m examples.simulate_events to generate more fictional events.

The generic webhook accepts the raw JSON body signed as X-Signature: sha256=HEX_HMAC using the configured webhook secret. The API authenticates producers and reviewers with distinct bearer keys.

## Technical decisions

- A TF-IDF logistic regression model trains on 24 short synthetic phrases across four categories. Low-confidence results route to unknown. Isolation Forest trains on seeded synthetic numerical features.
- Correlation counts events for the same fictional entity over five minutes of server ingestion time. It is not event-time streaming or causal incident detection.
- Trusted code selects actions from a small allowlist; ML cannot generate executable commands. High-risk and unknown runs require independent role approval.
- SQLite transactions atomically persist event and run, and separately commit each simulated action receipt with its checkpoint. Unique keys prevent duplicate local receipts. The worker never calls external tools.
- Fault injection is available through Store.tick(fail=True) in tests; exponential delays and three attempts lead to dead letter. Authorized replay resumes from the stored checkpoint.
- The local queue uses SQLite writer serialization rather than distributed leases. There is no external exactly-once guarantee.

## Test and evaluate

```bash
python -m pytest -q
python -m evaluation.benchmark
```

CI runs tests and writes the generated benchmark to an Actions artifact. The benchmark uses eight separate synthetic text examples and 200 numerical examples. It measures classifier-only predictions, not the confidence rejection policy, plus anomaly precision, recall, F1 and false alarm rate. The evaluation distributions are deliberately simple; no production performance is claimed. Test and benchmark results are not pre-populated.

## Security and limitations

Local demonstration only. Do not supply personal data, real credentials or production event payloads. Events are stored in SQLite; the API exposes run metadata to both demo roles. HMAC protects authenticity but this version has no signature timestamp window; duplicate keys are retained indefinitely. Shared role keys are not individual identity. Set TRIGGERAI_DEMO=false and configure distinct strong keys and webhook secret for non-demo mode. Production needs tenant isolation, real identity, TLS, retention limits, rate limits, encrypted storage, schema/version migration, operational monitoring and independently validated security controls.

No live GuardMesh or TriageAI calls, generative LLM, Kafka, Redis, PostgreSQL, distributed workers or cloud deployment are implemented. See [integration design](docs/integration.md). These are future improvements, not resume claims. Docker and CI configurations are provided; verify their execution before relying on them.

Review and personalize the AI-assisted code. Credit original inspiration. License for this independent implementation remains open pending repository owner selection.
