# TrustLens AI 2.0

**Pause. Check. Then decide.**

TrustLens is a web app for checking suspicious links and digital messages. It brings five checks into one place: URLs, messages, call transcripts, emails, and QR codes. Reports show the signals behind a result and explain what the check could not establish.

[Open the live app](https://trustlens-ai-ng.vercel.app/) · [Source code](https://github.com/r3con-ng/Trustlens-AI)

![TrustLens dashboard](docs/trustlens-dashboard.png)

## What it checks

| Check | What you can submit |
| --- | --- |
| URL | A web address |
| Message | An SMS, chat, or other short message |
| Call transcript | Text from a conversation or phone call |
| Email | Pasted email content or a `.eml` file |
| QR code | A QR image or decoded text |

The interface is available in English and Hindi. Message checks also account for common English, Hindi, and Hinglish wording.

## How it works

Each scanner combines input-specific checks with a shared reporting layer. URL checks can use a current URLhaus reputation snapshot when configured. An optional OpenRouter integration can prioritize existing evidence; it does not create findings or change the assessment. Only explicitly configured free-tier model IDs ending in `:free` are accepted, and the request contains predefined evidence codes, sources, and severity—not submitted text or destination URLs. The bundled URL and message classifiers are retained for evaluation and do not affect user-facing results. Their datasets, evaluation, and current limitations are documented in the [model card](ml/README.md).

A report is marked **Suspicious** or **Inconclusive**. An inconclusive result is not a safety guarantee, and a suspicious result is not a definitive attribution. TrustLens is a decision-support tool, not a replacement for independent verification.

Submitted links are not opened, DNS is not resolved, remote email content is not loaded, and attachments are not executed. QR images are decoded in the browser before the destination text is reviewed and submitted. Saving a report is optional.

### Local-first audio milestone

A bounded first step is available at `/scan/audio` and `POST /api/v1/audio/intake`. With explicit consent it validates an audio file's container signature and size in memory (4 MiB maximum) and replaces the original filename before upload. **Transcription is not available and no audio is decoded, stored, or scored**; the response reports `not_available` and never fabricates a transcript or an audio-derived assessment. Threat analysis remains on the existing written call-transcript scanner. Model download sizes, compute, privacy, and hosting constraints for a future local speech-to-text stage are disclosed in [docs/local-first-audio-architecture.md](docs/local-first-audio-architecture.md).

## Tech stack

- **Frontend:** React, TypeScript, Vite
- **Backend:** Python, FastAPI, Pydantic
- **Database:** PostgreSQL for optional report history and reputation snapshots
- **Testing:** Pytest, Playwright, Ruff
- **Deployment:** Vercel

## Run locally

Requirements: Node.js 20.19+ or 22.12+, Python 3.12, and [uv](https://docs.astral.sh/uv/).

Start the API from the repository root:

```sh
uv sync --locked --python 3.12
uv run uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

In another terminal, install and start the frontend:

```sh
npm --prefix frontend ci
npm --prefix frontend run dev -- --host 127.0.0.1
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). The development server forwards `/api/v1` requests to the local API.

The core scanners work without external service credentials. Optional integrations and database-backed history can be configured with the variables listed in [`.env.example`](.env.example). Keep real credentials in your local environment; do not commit them.

## API

The API is served under `/api/v1`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Service status |
| `GET` | `/capabilities` | Configured features |
| `POST` | `/analyze/url` | Check a URL |
| `POST` | `/analyze/message` | Check a message |
| `POST` | `/analyze/call-transcript` | Check a call transcript |
| `POST` | `/analyze/email` | Check email content |
| `POST` | `/analyze/qr` | Check decoded QR content |
| `POST` | `/audio/intake` | Validate an audio container with explicit consent; transcription unavailable |

For the interactive API schema while running locally, open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

## Run the tests

Backend tests:

```sh
uv run pytest -q backend/tests
```

Frontend checks and browser tests:

```sh
npm --prefix frontend run typecheck
npm --prefix frontend run build
npm --prefix frontend test
```

The database-dependent backend tests require a disposable PostgreSQL database. See the test fixtures in `backend/tests/conftest.py` for the expected test database settings.

## Project layout

```text
backend/    API, analysis engines, integrations, and tests
frontend/   React application and browser tests
ml/         Model training code and evaluation results
scripts/    Database and deployment utilities
```

## Current limitations

- Results depend on the information supplied and the checks available at scan time.
- A URL reputation miss does not mean a site is safe.
- Email authentication results are analysed as supplied; TrustLens does not independently retrieve the sender's mail records.
- Call transcript analysis evaluates text, not a recording or a speaker's identity.
- Audio intake validates container signatures only; codec decoding, transcription, and audio-based threat assessment are not available, and free open-weight models require an explicit local download and sufficient CPU/RAM that the current serverless host cannot provide.
- The included classifiers have not met the project's requirements for use in user-facing decisions.

Contributions and issue reports are welcome. Please include a reproducible example without sharing private messages, credentials, or personal information.

## AI-assisted development

AI tools are part of the development workflow for research, planning, implementation assistance, debugging, integration, and documentation. The project owner directs the work, evaluates suggestions, selects changes, and remains responsible for reviewing and validating the implementation. AI output is not treated as authoritative or automatically correct.

See [AI_WORKFLOW.md](AI_WORKFLOW.md) for the development disclosure and validation boundary. Feature behavior, test coverage, and known limitations remain governed by the documentation above; this disclosure does not imply that every feature is independently verified.
