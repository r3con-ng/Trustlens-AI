# Evidence-only hybrid orchestration — call transcript milestone

Issue #2: a bounded validation milestone for the existing five-scanner architecture.
The call scanner accepts written transcripts, not audio, and does not intercept calls.
No new classifier, score, model promotion or live capture is introduced.

```mermaid
flowchart TD
  A[Written transcript and explicit options] --> B[Local deterministic wording and URL structure]
  S[Local URLhaus snapshot] --> B
  B --> C[Evidence report: Suspicious or Inconclusive]
  C --> D{Explicit explanation consent?}
  D -->|No| G[Return local report]
  D -->|Yes; sufficient findings| E[OpenRouter: code/source/severity only]
  E --> F[Validate allowlisted evidence ordering]
  F -->|Valid or unavailable check| G
  D -->|Not applicable| G
  H[URL and message ML shadow evaluation] -.-> I[Separate evaluation only]
```

## Responsibilities and trust boundaries

- **Deterministic scanner**: locally recognises patterns and language hints,
  parses embedded URL structure without opening or resolving submitted links,
  and produces the assessment and bilingual recommendations. Patterns may miss
  actual fraud or flag ordinary calls; they do not establish speaker identity.
- **Reputation**: local exact-URL digest matches against an independently refreshed
  URLhaus snapshot. Fresh matches carry source and snapshot timestamp; stale,
  missing or malformed snapshots are not configured or unavailable, never evidence of safety.
  No per-transcript query is sent to URLhaus.
- **Optional explanation**: the user must explicitly opt in via explain=true.
  With sufficient findings, the request sends only evidence code, source and
  severity to the configured provider; it requests no provider data collection.
  Provider policy is not an independently verified guarantee. No raw text,
  URL, history owner or credentials from the transcript are sent. The provider
  can see the configured API authorization header and coarse metadata.
- **Untrusted response**: strict JSON schema, up to three distinct existing codes.
  Render only locally authored bilingual titles, never provider prose.
  Timeouts, malformed output, rate limits and unknown or repeated codes fail
  closed to an unavailable explanation check. Report evidence, assessment,
  recommendations, null risk score and confidence remain unchanged.
- **ML**: existing URL/message evaluation or shadow runs are distinct from the
  transcript scanner; no trained transcript classifier is used or promoted.
- **Privacy**: raw transcript and URL path/query are not echoed in reports;
  response is no-store. Optional history separately requires explicit save and
  authorization; this milestone uses no history or real credentials. Report
  hostnames can still identify services. Application logs retain only bounded
  event metadata; provider exception text and error bodies are never logged.
  Avoid entering identifying details even in optional explanation mode.

## Verification

Synthetic English, Hindi and Hinglish fixtures; mocked provider transport only;
no submitted hostname DNS or connection; graceful provider failure and
missing/stale reputation. See backend/tests/test_call_hybrid.py. Existing
backend/browser CI remains the acceptance gate. Database tests require an
isolated PostgreSQL test role, never a production database.

Future: independently evaluate language coverage, review provider data handling,
and separately assess any classifier promotion or live audio capability. The bounded
local-first audio intake milestone and its disclosures are documented in
[local-first-audio-architecture.md](local-first-audio-architecture.md).
