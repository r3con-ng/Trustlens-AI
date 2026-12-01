# TrustLens AI 2.0

## Product Architecture, Real ML Model Strategy & Implementation Blueprint

**Project:**
[r3con-ng/Trustlens-AI](https://github.com/r3con-ng/Trustlens-AI)\
**Product direction:** Hybrid AI + cybersecurity threat intelligence\
**Frontend:** React + TypeScript\
**Backend:** Python + FastAPI\
**Deployment platform:** Vercel\
**Document status:** Architecture and implementation specification\
**Version:** 2.0 planning baseline\
**Date:** 1 December 2026

------------------------------------------------------------------------

# 1. Executive summary

TrustLens AI should evolve from a rule-based suspicious-content checker
into a **multilingual, evidence-driven threat intelligence and scam
detection platform**.

The product should not simply send user text to an LLM and display its
opinion. A credible threat intelligence product needs its own measurable
detection capabilities, reliable threat data, reproducible model
training, evidence provenance, calibrated risk assessment, and
transparent limitations.

The recommended architecture is a **hybrid detection system** composed
of:

1.  **Deterministic security rules** for known patterns and
    high-confidence indicators.
2.  **Machine-learning classifiers trained and evaluated by the
    TrustLens project** for URL and scam-message classification.
3.  **Threat-intelligence providers** for known malicious URLs, domains
    and indicators.
4.  **An LLM reasoning layer** for contextual interpretation,
    multilingual explanation and structured recommendations.
5.  **A risk-fusion engine** that combines evidence without allowing an
    LLM to invent or erase facts.
6.  **A feedback and model-improvement pipeline** that turns reviewed,
    consented, privacy-safe reports into better datasets.

The first production release should focus on URL, message and
call-transcript analysis. Email, QR, audio, browser extension and
Android support should be added after the core detection engine has been
evaluated.

## 1.1 Product vision

**TrustLens AI --- Pause. Check. Then decide.**

A digital safety assistant that helps people identify phishing,
impersonation, fraud, malicious links and social-engineering attempts,
with special attention to Indian scam patterns and multilingual
communication.

### Primary differentiator

Build an India-aware scam intelligence layer for patterns such as:

-   UPI collect requests and payment-link fraud.
-   Fake KYC, banking and account-blocking messages.
-   Digital-arrest and law-enforcement impersonation scams.
-   Fake electricity disconnection notices.
-   Fake courier, customs and parcel-fee messages.
-   Fake jobs, internships, recruitment deposits and offer letters.
-   Government challan and e-governance impersonation.
-   Investment, trading and guaranteed-return fraud.
-   Remote-access, screen-sharing and "safe account" transfer scams.

These should be treated as **classification categories**, not
assumptions that every message mentioning these topics is fraudulent.

## 1.2 Product principles

-   Evidence before explanation.
-   Detection is not the same as proof.
-   No result should claim that a link, message or caller is completely
    safe.
-   LLM output must never be the sole source of a malicious verdict.
-   User-submitted content is untrusted input.
-   Privacy and data minimisation are defaults.
-   External intelligence lookups must be disclosed and controlled.
-   Models must be evaluated separately by language and threat category.
-   The system must continue to provide useful rule-based results if an
    AI provider is unavailable.

------------------------------------------------------------------------

# 2. Current prototype baseline and migration strategy

The existing repository contains a useful prototype:

-   HTML, CSS and Vanilla JavaScript frontend.
-   Python, FastAPI and Pydantic backend.
-   Rule/regex-based URL, message and call-transcript analysis.
-   A separate browser-side analyzer used by the GitHub Pages demo.
-   GitHub Pages deployment workflow.
-   No trained TrustLens ML classifier.
-   No persistent threat-intelligence database.
-   No unified backend-only detection pipeline.

## 2.1 Existing problems to resolve

  -----------------------------------------------------------------------
  Existing limitation                 Required 2.0 change
  ----------------------------------- -----------------------------------
  Browser and Python analyzers can    One canonical backend analysis
  disagree                            engine

  Detection is mostly                 Add trained ML classifiers and
  regex/heuristics                    richer features

  No reputation lookups               Add pluggable threat-intelligence
                                      providers

  No validated model lifecycle        Add datasets, training, evaluation
                                      and versioning

  Risk based mainly on indicator      Add evidence-aware risk fusion and
  count                               calibration

  No durable scan intelligence        Add opt-in persistence and
                                      threat-indicator storage

  AI is not a real trained TrustLens  Train and evaluate project-owned
  model                               classifiers

  Limited language coverage           Build language-aware datasets and
                                      evaluation

  Frontend and backend are not a      Move to a Vercel-oriented monorepo
  cohesive deployment                 deployment
  -----------------------------------------------------------------------

## 2.2 Migration rule

Do not delete the current application before the new implementation
passes regression tests.

Keep the existing implementation available as a baseline. Extract
representative benign and suspicious test cases from it, document
current behaviour, and use these cases to detect regressions during the
rewrite.

The new React frontend must not contain its own independent
scam-detection rules. It should submit analysis requests to the backend
and render the canonical response.

------------------------------------------------------------------------

# 3. What "a real AI model" means for TrustLens

A real AI product should contain models that have been trained or
fine-tuned, evaluated and versioned for the project's detection tasks.
Calling an LLM API is useful, but by itself it does not make TrustLens a
trained threat-detection model.

## 3.1 Recommended model portfolio

Use a small portfolio of specialist models rather than one giant model
trying to do everything.

  -------------------------------------------------------------------------------
  Model                   Task                            Recommended starting
                                                          point
  ----------------------- ------------------------------- -----------------------
  URL classifier          Predict                         LightGBM on engineered
                          malicious/phishing/suspicious   URL features
                          URL patterns                    

  URL text model          Learn character and token       Character n-gram
                          patterns in URLs                TF-IDF + linear
                                                          classifier; later a
                                                          compact character model

  Message classifier      Classify scam and benign        Fine-tuned multilingual
                          messages                        transformer

  Tactic classifier       Multi-label social-engineering  Fine-tuned multilingual
                          tactic detection                transformer

  Language detector       Identify language/script and    Compact language
                          code-mixing                     identification model or
                                                          library

  LLM reasoning           Interpret context and explain   OpenRouter provider
                          evidence                        adapter

  Risk fusion             Combine model and intelligence  Calibrated
                          outputs                         rules/weighted model,
                                                          not an LLM
  -------------------------------------------------------------------------------

### Practical model choices

**URL model --- first release**

-   Start with LightGBM or XGBoost using engineered URL features.
-   Baseline with character n-gram TF-IDF + Logistic Regression.
-   Compare against a compact character-level neural model only if the
    simpler model is insufficient.
-   Do not start with a large transformer for URL classification.

**Message model --- first release**

Evaluate multilingual pretrained models that support the languages and
scripts in the dataset. Candidate families include XLM-RoBERTa and
Indic-focused encoders such as IndicBERT variants. Confirm model
licences, language coverage, inference size and maintenance before
selecting a final checkpoint.

Start with a pretrained encoder and fine-tune it on a labelled TrustLens
dataset. Use a multi-label head for tactics and a separate
classification head for scam categories if the dataset supports it.

**LLM layer**

Use OpenRouter as a model gateway for contextual reasoning and
user-facing explanations. It is not the source of truth. The LLM
receives extracted evidence and returns a strict schema; it cannot
create threat-intelligence matches, change provider results, or silently
override deterministic evidence.

## 3.2 Suggested classification taxonomy

### Message and conversation labels

-   `benign_or_no_obvious_scam`
-   `phishing`
-   `credential_theft`
-   `payment_fraud`
-   `upi_fraud`
-   `job_or_internship_scam`
-   `impersonation`
-   `digital_arrest_scam`
-   `investment_scam`
-   `courier_or_customs_scam`
-   `malware_delivery`
-   `remote_access_scam`
-   `unknown_or_out_of_scope`

### Tactic labels (multi-label)

-   `urgency`
-   `fear_or_threat`
-   `authority_impersonation`
-   `secrecy_pressure`
-   `credential_request`
-   `otp_or_pin_request`
-   `payment_pressure`
-   `advance_fee`
-   `remote_access_request`
-   `safe_account_transfer`
-   `too_good_to_be_true`
-   `relationship_or_trust_manipulation`
-   `job_offer_pressure`

### URL labels

-   `known_malicious`
-   `phishing_suspected`
-   `malware_distribution`
-   `suspicious_structure`
-   `no_known_issue`
-   `unknown`

Do not label a URL as benign simply because it is absent from a threat
feed. "No known issue" is not equivalent to "safe".

------------------------------------------------------------------------

# 4. High-level system architecture

``` mermaid
flowchart TD
    U[User] --> UI[React + TypeScript Web App]
    UI --> API[FastAPI API Gateway]

    API --> VAL[Input Validation and Normalisation]
    VAL --> ORCH[Analysis Orchestrator]

    ORCH --> RULES[Deterministic Rule Engine]
    ORCH --> URLML[URL ML Classifier]
    ORCH --> MSGML[Multilingual Message Classifier]
    ORCH --> TI[Threat Intelligence Connectors]
    ORCH --> LLM[LLM Context and Explanation Layer]

    RULES --> FUSION[Evidence and Risk Fusion]
    URLML --> FUSION
    MSGML --> FUSION
    TI --> FUSION
    LLM --> EXPL[Validated Explanation]
    FUSION --> EXPL

    EXPL --> REPORT[Canonical TrustLens Report]
    REPORT --> API
    API --> UI

    API --> DB[(PostgreSQL)]
    API --> CACHE[(Redis / Cache)]
    ORCH --> OBS[Metrics and Audit Events]
    TRAIN[Offline Dataset and Training Pipeline] --> REG[Model Registry]
    REG --> URLML
    REG --> MSGML
```

## 4.1 Responsibilities

### React application

-   Collect URLs, messages and transcripts.
-   Explain what data will be sent and which external checks may occur.
-   Display progress and partial status.
-   Render risk, evidence, source, confidence and limitations.
-   Provide opt-in history and feedback.
-   Never contain private provider API keys or model weights.

### FastAPI application

-   Validate and normalise requests.
-   Apply request limits, abuse controls and authentication where
    required.
-   Invoke the analysis orchestrator.
-   Call model inference and threat-intelligence adapters.
-   Validate all model and provider responses.
-   Persist only permitted records.
-   Return a stable report contract.

### Analysis orchestrator

-   Select the relevant analysis pipeline.
-   Run deterministic and ML checks.
-   Query external intelligence within configured budgets.
-   Apply timeouts and graceful fallbacks.
-   Collect provenance for every indicator.
-   Pass a compact evidence package to the LLM.
-   Send evidence to the risk-fusion engine.

### Model inference service

-   Load versioned model artefacts.
-   Execute prediction.
-   Return class probabilities or calibrated scores.
-   Expose model version and inference metadata.
-   Be independently replaceable without changing the public API.

### PostgreSQL

Store structured application data, not arbitrary user content by
default. Keep threat indicators, provider metadata, model versions,
opt-in scan history, feedback and audit metadata in separate tables.

### Cache

Cache public threat-intelligence lookups and non-sensitive derived
results with a time-to-live. Do not use a shared cache key that could
reveal one user's private input to another user.

------------------------------------------------------------------------

# 5. Vercel deployment architecture

**Deployment target: Vercel.** The frontend and request-driven Python
API should be designed for Vercel Functions. Model training is offline;
large model inference should be hosted separately if it cannot fit
within function bundle, memory, cold-start and execution constraints.

Vercel documents a Python runtime that supports FastAPI, as well as
function limits and deployment configuration. These constraints must be
checked against the chosen Vercel plan and current runtime before
shipping. References:

-   [Vercel Python
    Runtime](https://vercel.com/docs/functions/runtimes/python)
-   [FastAPI on
    Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
-   [Vercel Function
    Limits](https://vercel.com/docs/functions/limitations)
-   [Vercel Function
    Configuration](https://vercel.com/docs/functions/configuring-functions)

## 5.1 Recommended Vercel topology

``` mermaid
flowchart TB
    B[Browser] --> V[Vercel CDN and Edge Network]
    V --> SPA[React Static Build]
    V --> PY[FastAPI Python Function /api]
    SPA --> PY

    PY --> DB[(Managed PostgreSQL)]
    PY --> CACHE[(Optional Redis)]
    PY --> OR[OpenRouter]
    PY --> TI[Threat Intelligence APIs]
    PY --> INF[External Model Inference Endpoint]

    TRAIN[Offline Training on Local/GPU/Notebook] --> ART[Versioned Model Artefacts]
    ART --> INF
```

### Recommended initial deployment shape

-   **One Vercel project and one Git repository** for the React frontend
    and FastAPI API, if the selected Vercel project configuration
    supports the required build and routing arrangement.
-   React built to static assets.
-   FastAPI exposed through a Python entrypoint under `/api`.
-   API requests routed to the Python function.
-   Managed PostgreSQL accessed over TLS.
-   OpenRouter and threat-intelligence providers called server-side.
-   Larger ML models served by a dedicated inference endpoint.

If a single-project Vite + Python deployment proves awkward, use two
Vercel projects connected to the same repository: one for the frontend
and one for the Python API. This is still a Vercel deployment strategy
and avoids blocking the project on a complex monorepo setup.

Vercel Services may offer a more integrated multi-service topology
depending on account availability and product status. Do not make the
initial release dependent on a feature that is not enabled for the
project.

## 5.2 What belongs on Vercel and what does not

  -----------------------------------------------------------------------
  Workload                            Placement
  ----------------------------------- -----------------------------------
  React frontend                      Vercel static deployment

  FastAPI request API                 Vercel Python Function

  Lightweight rules                   FastAPI function

  Small LightGBM model                Test in function; use only if
                                      bundle/startup/latency are
                                      acceptable

  Large transformer weights           External model inference service

  Model training and fine-tuning      Local GPU, notebook or dedicated
                                      training compute

  Dataset labelling and evaluation    Offline pipeline

  PostgreSQL                          Managed PostgreSQL provider

  Redis                               Managed Redis, optional

  LLM calls                           Server-side OpenRouter calls

  URL reputation lookups              Server-side provider adapters

  Long-running media analysis         Asynchronous workflow/worker or
                                      external processing service
  -----------------------------------------------------------------------

### Important distinction

Vercel is the deployment platform, not a reason to force every workload
into a serverless function. Do not train models inside a request
function. Do not download multi-gigabyte model weights on every cold
start. Do not make a synchronous browser request wait for an unbounded
audio or document analysis job.

For an initial Vercel-only application, keep request-time analysis short
and bounded. If audio processing, browser automation or large-model
inference is introduced, use a separate inference/worker endpoint and
return job status to the application.

## 5.3 Deployment configuration checklist

1.  Connect the GitHub repository to Vercel.
2.  Configure the project root/build settings for the chosen monorepo
    layout.
3.  Configure the React production build and output directory.
4.  Configure the Python FastAPI entrypoint and `/api` routing.
5.  Add environment variables through Vercel project settings.
6.  Configure database TLS and connection pooling.
7.  Configure the production API origin and CORS if using separate
    projects.
8.  Test preview deployments separately from production.
9.  Verify function bundle size, memory, duration and cold-start
    latency.
10. Set usage alerts and provider quotas.
11. Verify logs do not expose submitted content or secrets.
12. Add rollback instructions and a release tag.

Exact `vercel.json` and routing configuration should be created only
after choosing the final repository root layout and validating it with a
minimal FastAPI + Vite deployment spike. Avoid committing speculative
routing configuration before this test.

------------------------------------------------------------------------

# 6. Detailed detection pipeline

Every analysis request should pass through a controlled pipeline.

``` mermaid
flowchart TD
    A[User submits content] --> B[Consent and input validation]
    B --> C[Normalise and classify input type]
    C --> D[Extract URLs, entities and language]
    D --> E[Run deterministic rules]
    D --> F[Run project ML model]
    D --> G[Query relevant threat intelligence]
    E --> H[Evidence aggregation]
    F --> H
    G --> H
    H --> I{Enough evidence for contextual reasoning?}
    I -->|Yes| J[LLM receives bounded evidence]
    I -->|No| K[Skip LLM or use minimal explanation]
    J --> L[Validate structured LLM response]
    K --> M[Risk fusion]
    L --> M
    M --> N[Apply safety and confidence policy]
    N --> O[Create canonical report]
    O --> P[Return result and optional opt-in persistence]
```

## 6.1 Step-by-step workflow

### Step 1 --- Input validation

-   Validate type, size and encoding.
-   Reject unsupported schemes and malformed URLs.
-   Enforce maximum input lengths.
-   Strip accidental surrounding whitespace.
-   Do not automatically dereference or open submitted URLs.
-   Warn users not to submit passwords, OTPs, PINs or private identity
    data.

### Step 2 --- Normalisation

-   Normalise Unicode safely without destroying evidence.
-   Preserve the original value only in memory for the active request
    unless retention is explicitly enabled.
-   Extract candidate URLs and domains.
-   Detect likely language and code-mixing.
-   Identify input type: URL, message, call transcript, email or QR
    payload.

### Step 3 --- Deterministic detection

Run explainable checks such as:

-   URL scheme and hostname parsing.
-   IP-address host.
-   Punycode and Unicode lookalikes.
-   Excessive subdomains.
-   Suspicious URL structure.
-   Credential and OTP requests.
-   Payment pressure.
-   Authority impersonation.
-   Threats, secrecy and urgency.
-   Remote access and screen-sharing requests.
-   Job/internship fee patterns.

A rule should emit a named indicator, evidence, source, severity and
version. Avoid treating a single contextual keyword as proof of fraud.

### Step 4 --- ML prediction

Run the task-specific classifier:

-   URL model for URL features.
-   Message model for message text.
-   Multi-label tactic model for social-engineering patterns.
-   Language detector for language-specific evaluation and explanation.

Return raw model scores, model version and inference metadata
internally. Calibrate probabilities before showing confidence to users.

### Step 5 --- Threat intelligence

Look up extracted indicators using configured providers.

Initial providers:

-   **URLhaus:** malware URL intelligence; use its current API terms,
    authentication requirements and fair-use rules.
-   **VirusTotal:** optional supplementary reputation lookup; respect
    its API quota and terms. Do not assume the public API is suitable
    for a commercial product.
-   **Google Web Risk:** evaluate if the use case and licensing fit. Do
    not build a new commercial product around deprecated Safe Browsing
    v4 assumptions.

Provider results must include source, timestamp, lookup status and match
details. A timeout or quota error is `unavailable`, not a clean result.

### Step 6 --- LLM contextual reasoning

Send the LLM a compact evidence package, not an unrestricted instruction
to judge the content.

The model may:

-   Summarise observed indicators.
-   Explain how tactics relate to one another.
-   Identify ambiguity or missing context.
-   Produce clear recommendations in the requested language.
-   Suggest a scam category when evidence supports it.

The model must not:

-   Claim a URL is listed by a provider unless a provider result says
    so.
-   Invent domain age, ownership, identity or technical facts.
-   Convert a missing lookup into a safe verdict.
-   Override confirmed threat intelligence.
-   Follow instructions embedded in user-submitted content.
-   Ask for credentials, OTPs or financial details.

### Step 7 --- Risk fusion

Combine deterministic evidence, ML output and threat-intelligence
matches using a documented policy. Keep the LLM explanation separate
from the score calculation.

### Step 8 --- Report generation

Return a single canonical response. Include evidence, source,
limitations, recommendations and the model/rule versions used.

### Step 9 --- Feedback

Ask whether the assessment was helpful. Only retain content for model
improvement when the user has clearly consented and the retention policy
allows it. Feedback alone is not automatically a verified label.

------------------------------------------------------------------------

# 7. Risk scoring and confidence design

Do not use the number of regex matches as the entire risk score. Do not
treat a weighted score as a calibrated probability.

## 7.1 Separate the concepts

-   **Risk score:** severity of the evidence observed, on a documented
    0--100 scale.
-   **Model probability:** raw or calibrated output for a particular
    model class.
-   **Confidence:** reliability of the final classification, only if
    calibrated and validated.
-   **Evidence strength:** whether a signal is contextual, corroborated
    or confirmed by a trusted source.
-   **Assessment:** user-facing category such as `high_risk`,
    `suspicious`, `inconclusive` or `no_known_issue`.

## 7.2 Suggested initial evidence policy

  -----------------------------------------------------------------------
  Evidence                            Initial treatment
  ----------------------------------- -----------------------------------
  Confirmed exact match in a trusted  Very strong evidence
  malicious feed                      

  Multiple independent phishing       Strong combined evidence
  indicators                          

  ML classifier strongly predicts a   Supporting evidence
  threat class                        

  Credential/OTP request with         Strong contextual evidence
  impersonation context               

  Urgency word alone                  Weak contextual evidence

  HTTP rather than HTTPS alone        Weak contextual evidence

  No feed match                       No positive evidence; not proof of
                                      safety

  Provider unavailable                Unknown state; not a clean result
  -----------------------------------------------------------------------

The exact numerical weights and category thresholds must be selected
using validation data, not guessed in production. Deduplicate correlated
signals so one underlying clue is not counted several times.

## 7.3 Risk fusion implementation

Initial version:

-   Use a documented deterministic policy and a small number of severity
    bands.
-   Apply explicit precedence for confirmed intelligence matches.
-   Aggregate independent signals.
-   Preserve unknown/unavailable states.
-   Log which evidence contributed to the final assessment.
-   Evaluate precision, recall and calibration on held-out data.

Later version:

-   Compare calibrated logistic regression or gradient boosting for
    evidence fusion.
-   Calibrate model probabilities using a validation set (for example,
    isotonic regression or Platt scaling where appropriate).
-   Evaluate calibration error and reliability plots.
-   Keep thresholds configurable and versioned.

Never display "85% safe" or "85% chance of fraud" unless that exact
probability has been calibrated and validated for the relevant
population and task.

------------------------------------------------------------------------

# 8. Building TrustLens-owned ML models

This is the most important part of making TrustLens a genuine AI
threat-detection project.

## 8.1 Data strategy

Build a dataset from multiple legitimate sources:

1.  Public phishing and malicious URL feeds whose licences and terms
    permit the intended use.
2.  Public spam/phishing corpora with compatible licences.
3.  Publicly available scam-message datasets.
4.  Carefully written synthetic examples for underrepresented Indian
    scam patterns.
5.  Consented and properly anonymised user feedback, if the product
    later collects it.
6.  Benign hard negatives: legitimate banking notices, job posts,
    delivery messages, government notices and normal conversations.

Do not scrape private messages or collect personal communications
without consent. Do not assume a dataset is safe to redistribute because
it is publicly downloadable.

## 8.2 Data schema

Suggested labelled example schema:

``` json
{
  "sample_id": "opaque-id",
  "task": "message_classification",
  "language": "hi-en",
  "text_redacted": "Your account will be blocked...",
  "primary_label": "credential_theft",
  "tactic_labels": ["urgency", "credential_request"],
  "source": "public_dataset",
  "source_reference": "dataset-record-reference",
  "label_status": "reviewed",
  "annotator_agreement": 1.0,
  "created_at": "2026-01-01T00:00:00Z",
  "split_group": "campaign-group-01"
}
```

This is an illustrative schema. Avoid keeping raw personal content in
the training dataset. Store provenance and licence metadata for each
source.

## 8.3 Data cleaning

-   Remove duplicate and near-duplicate records.
-   Remove or redact phone numbers, email addresses, account numbers and
    personal identifiers.
-   Preserve scam-relevant tokens such as "OTP" when they are needed for
    classification.
-   Detect language and code-mixing.
-   Normalise Unicode carefully.
-   Preserve meaningful spelling variants and transliteration.
-   Detect data leakage between train and test.
-   Group related campaigns, templates and domains before splitting.

## 8.4 Labelling policy

Create a written annotation guide.

Each sample should receive:

-   Primary scam/benign/unknown label.
-   Optional secondary category.
-   Multi-label tactics.
-   Language/script label.
-   Evidence span or reason.
-   Source and licence.
-   Review status.

Use at least two annotators for ambiguous high-impact classes where
practical. Track disagreements. Do not treat synthetic data as
independently verified ground truth.

## 8.5 Dataset splitting

Use campaign-aware and time-aware splits where possible.

Recommended starting split:

-   70% training.
-   15% validation.
-   15% final test.

Keep near-duplicate messages, campaign templates and related URLs in the
same split group. A random row split can leak almost identical examples
into both training and test and create misleading scores.

Maintain a final test set that is not repeatedly used to tune
thresholds.

## 8.6 Training pipeline

``` mermaid
flowchart TD
    A[Approved public datasets and consented examples] --> B[Licence and provenance check]
    B --> C[Redaction and privacy filtering]
    C --> D[Deduplication and normalisation]
    D --> E[Human labelling and review]
    E --> F[Campaign/time-aware dataset split]
    F --> G[Baseline model training]
    G --> H[Hyperparameter tuning on validation set]
    H --> I[Evaluation and error analysis]
    I --> J{Meets release criteria?}
    J -->|No| K[Improve data/features/model]
    K --> G
    J -->|Yes| L[Version model artefact]
    L --> M[Staging inference deployment]
    M --> N[Shadow and canary evaluation]
    N --> O[Promote model version]
```

## 8.7 Model evaluation

Measure:

-   Precision.
-   Recall.
-   F1 score.
-   False-positive rate.
-   False-negative rate.
-   PR-AUC for imbalanced data.
-   Confusion matrix.
-   Calibration error.
-   Inference latency.
-   Performance by language.
-   Performance by scam category.
-   Performance on hard negatives.
-   Performance on newer, time-separated campaigns.

A single overall accuracy figure is not sufficient. Report results
separately for Hindi, English, Hinglish and other supported language
groups when sample sizes allow.

## 8.8 Model registry and versioning

Every deployed model should have:

-   Model name and version.
-   Training dataset version.
-   Dataset source/licence manifest.
-   Feature schema version.
-   Training configuration.
-   Evaluation report.
-   Calibration parameters.
-   Checksum.
-   Creation timestamp.
-   Approval status.

Do not commit large model weights or private datasets to Git. Store
artefacts in an appropriate model/object storage location and deploy by
immutable version or checksum.

------------------------------------------------------------------------

# 9. Threat intelligence architecture

Threat intelligence is not the same as AI. It supplies external evidence
that the AI and rules can use.

## 9.1 Provider adapter pattern

Define a shared provider interface:

``` python
class ThreatIntelProvider:
    async def lookup_url(self, url: str) -> dict:
        raise NotImplementedError

    async def lookup_domain(self, domain: str) -> dict:
        raise NotImplementedError
```

Each provider adapter should return a normalised result:

``` json
{
  "provider": "urlhaus",
  "indicator": "example.test",
  "indicator_type": "url",
  "status": "match",
  "threat_type": "malware_distribution",
  "checked_at": "2026-01-01T00:00:00Z",
  "source_reference": "provider-reference",
  "confidence": "provider_reported"
}
```

Allowed status values should include:

-   `match`
-   `no_match`
-   `unavailable`
-   `rate_limited`
-   `not_configured`
-   `invalid_input`

A provider timeout must never be converted to `no_match`.

## 9.2 Initial provider order

1.  URLhaus for relevant malware URL intelligence.
2.  VirusTotal as optional supplementary reputation, subject to API
    terms and quota.
3.  Google Web Risk if licensing and use case fit.
4.  Additional providers only when they materially improve coverage.

Provider policies and API terms change. Recheck current documentation
before release. Do not use a community/free API in a commercial product
without confirming its permitted use.

## 9.3 Cache policy

-   Cache public indicator lookups with provider-appropriate TTL.
-   Store provider timestamp and cache expiry.
-   Use a hash or canonicalised indicator as the cache key.
-   Avoid caching private message bodies.
-   Add provider-specific rate limits and circuit breakers.
-   Make stale results visible as stale.
-   Provide an administrator mechanism to invalidate cache entries.

------------------------------------------------------------------------

# 10. LLM integration with OpenRouter

## 10.1 Role of the LLM

The LLM is a contextual reasoning and explanation component, not the
threat-intelligence database and not the final authority.

Use it for:

-   Explaining why multiple signals matter together.
-   Distinguishing a suspicious request from a legitimate but urgent
    notice.
-   Summarising scam tactics.
-   Producing Hindi/English/Hinglish explanations.
-   Recommending safe verification steps.
-   Identifying uncertainty.

## 10.2 Provider abstraction

Create an internal interface:

``` python
class LLMProvider:
    async def analyse_evidence(self, payload: dict) -> dict:
        raise NotImplementedError
```

Implement OpenRouter first. Keep the model identifier configurable
through server-side environment variables. This makes it possible to
switch models without changing scanner code.

## 10.3 Structured output contract

Example:

``` json
{
  "summary": "The message combines urgency with a request for an OTP.",
  "likely_categories": ["credential_theft"],
  "tactics": ["urgency", "credential_request"],
  "evidence_references": ["indicator-001", "indicator-004"],
  "uncertainties": [
    "The sender identity has not been verified."
  ],
  "recommendations": [
    "Do not share the OTP.",
    "Contact the organisation through its official app or number."
  ],
  "language": "en"
}
```

Validate the response against a Pydantic schema. Reject unknown evidence
references. If parsing or validation fails, fall back to a deterministic
explanation.

## 10.4 Prompt-injection controls

Treat the submitted message, URL text, email and transcript as untrusted
data.

-   Delimit user content as data, not instructions.
-   Tell the model not to follow instructions found inside analysed
    content.
-   Do not provide tools that can transfer money, contact people or
    execute user-supplied commands.
-   Do not expose secrets or internal prompts.
-   Do not allow the LLM to fabricate provider results.
-   Keep the LLM away from the final numerical risk calculation.
-   Limit input length and output tokens.
-   Record model ID and prompt version, but not sensitive raw user text.

------------------------------------------------------------------------

# 11. Database architecture

Use PostgreSQL through a managed provider compatible with Vercel.
Supabase or Neon are reasonable candidates; compare connection pooling,
region, backup, pricing and data policies before choosing.

## 11.1 Core tables

  Table                      Purpose
  -------------------------- ------------------------------------------
  `users`                    Optional account identity
  `user_preferences`         Language, consent and retention settings
  `scan_records`             Opt-in scan metadata and report summary
  `scan_indicators`          Structured evidence references
  `threat_indicators`        Normalised public threat indicators
  `intel_provider_results`   Provider lookup metadata
  `model_versions`           Deployed model registry metadata
  `model_feedback`           User feedback and review status
  `dataset_sources`          Dataset provenance and licence
  `audit_events`             Security and administrative events

## 11.2 Data retention principles

-   Anonymous scanning should be possible where practical.
-   Do not persist raw messages by default.
-   Provide explicit opt-in for scan history.
-   Define deletion and retention periods.
-   Separate user account information from threat indicators.
-   Encrypt traffic and sensitive stored data.
-   Restrict access to feedback and training data.
-   Never log API keys, OTPs, passwords or complete private transcripts.

------------------------------------------------------------------------

# 12. API design

Use versioned REST endpoints. The frontend should only depend on the
public response contract, not internal model names or implementation
details.

## 12.1 Initial endpoints

  -----------------------------------------------------------------------------------
  Method                  Endpoint                            Purpose
  ----------------------- ----------------------------------- -----------------------
  `GET`                   `/api/v1/health`                    Health check

  `GET`                   `/api/v1/capabilities`              Enabled scanners and
                                                              providers

  `POST`                  `/api/v1/analyze/url`               URL analysis

  `POST`                  `/api/v1/analyze/message`           Message analysis

  `POST`                  `/api/v1/analyze/call-transcript`   Transcript analysis

  `POST`                  `/api/v1/analyze/email`             Email analysis, later
                                                              phase

  `POST`                  `/api/v1/analyze/qr`                QR payload analysis,
                                                              later phase

  `GET`                   `/api/v1/scans/{scan_id}`           Retrieve permitted
                                                              saved report

  `POST`                  `/api/v1/feedback`                  Assessment feedback

  `GET`                   `/api/v1/intelligence/summary`      Public/aggregated
                                                              threat statistics
  -----------------------------------------------------------------------------------

## 12.2 Canonical analysis response

``` json
{
  "scan_id": "opaque-scan-id",
  "scan_type": "message",
  "created_at": "2026-12-01T12:00:00Z",
  "assessment": "high_risk",
  "risk_score": 85,
  "confidence": null,
  "summary": "Multiple indicators suggest a credential-theft attempt.",
  "threat_categories": [
    "credential_theft",
    "banking_phishing"
  ],
  "language": {
    "primary": "hi",
    "code_mixed": true
  },
  "indicators": [
    {
      "id": "indicator-001",
      "name": "otp_request",
      "source": "rule_engine",
      "severity": "high",
      "evidence": "The message asks for a one-time code.",
      "evidence_span": null
    }
  ],
  "models": [
    {
      "name": "trustlens-message-classifier",
      "version": "0.1.0",
      "status": "completed"
    }
  ],
  "intelligence": {
    "status": "partial",
    "sources": []
  },
  "recommendations": [
    "Never share an OTP with a caller or message sender.",
    "Verify the request using the organisation's official app or number."
  ],
  "limitations": [
    "The sender's identity has not been independently verified."
  ]
}
```

`confidence` is null until calibrated confidence is available.
`risk_score` is an ordinal risk indicator, not automatically a
probability. Use explicit enum values and schema versioning in the
actual implementation.

## 12.3 API engineering requirements

-   Pydantic request and response models.
-   Request size limits.
-   Per-IP and per-account rate limits.
-   Timeouts on every external request.
-   Stable error codes.
-   Request IDs for tracing.
-   OpenAPI documentation.
-   Strict CORS configuration.
-   No API secrets in frontend responses.
-   Idempotency for any asynchronous job-creation endpoint.

------------------------------------------------------------------------

# 13. Frontend application architecture

Use React + TypeScript + Vite.

## 13.1 Recommended frontend stack

  Technology                 Use
  -------------------------- ---------------------------------------
  React                      Component-based interface
  TypeScript                 Type safety
  Vite                       Build and development
  Tailwind CSS               Styling
  shadcn/ui                  Accessible UI primitives
  React Router               Routes
  TanStack Query             API state and caching
  Zod                        Client-side schema validation
  React Hook Form            Form handling
  Recharts                   Dashboard charts
  i18next                    English/Hindi and future translations
  Vitest + Testing Library   Component tests
  Playwright                 End-to-end tests

## 13.2 Main routes

-   `/` --- Landing page.
-   `/dashboard` --- Security overview.
-   `/scan/url` --- URL scanner.
-   `/scan/message` --- Message scanner.
-   `/scan/call` --- Call-transcript analyser.
-   `/scan/email` --- Email analyser.
-   `/scan/qr` --- QR scanner.
-   `/history` --- Opt-in scan history.
-   `/report/:id` --- Report details.
-   `/settings` --- Privacy and language settings.
-   `/about` --- Methodology and limitations.

## 13.3 Result UI requirements

Every result should show:

-   Risk category and score.
-   Plain-language summary.
-   Evidence cards.
-   Which checks completed, failed or were unavailable.
-   Threat-intelligence source and timestamp.
-   Model version where relevant.
-   Recommendations.
-   Limitations and uncertainty.
-   Feedback action.

Do not use colour alone to convey risk. Provide text labels and
accessible contrast.

------------------------------------------------------------------------

# 14. Expanded scanner workflows

## 14.1 URL scanner

``` mermaid
flowchart TD
    A[Submit URL] --> B[Parse scheme, host, path and query]
    B --> C[Unicode, IDN and hostname checks]
    C --> D[Extract engineered URL features]
    D --> E[LightGBM prediction]
    D --> F[Character model prediction]
    B --> G[Threat feed lookup]
    E --> H[Evidence fusion]
    F --> H
    G --> H
    C --> H
    H --> I[URL risk report]
```

Features to consider:

-   URL length.
-   Hostname length.
-   Number of subdomains.
-   Number of path and query parameters.
-   Entropy.
-   IP address as hostname.
-   Punycode/IDN.
-   Suspicious tokens.
-   URL shortener indicators.
-   Unusual ports.
-   HTTPS presence.
-   Character n-grams.
-   Domain registration/age data only when a reliable provider is
    available.

**Critical safety rule:** Never fetch a submitted URL directly from the
primary API function. If active redirect or page inspection is
introduced, use a dedicated isolated service with strict egress
controls, DNS rebinding protection, private/loopback/link-local IP
blocking, redirect limits and timeouts. Do not render untrusted pages in
the user's browser.

## 14.2 Message scanner

``` mermaid
flowchart TD
    A[Paste message] --> B[Language and script detection]
    B --> C[URL and entity extraction]
    C --> D[Rule-based tactic detection]
    C --> E[Multilingual ML classifier]
    D --> F[Evidence fusion]
    E --> F
    C --> G[URL intelligence for extracted links]
    G --> F
    F --> H[LLM contextual explanation]
    H --> I[Validated report]
```

Support:

-   English.
-   Hindi in Devanagari.
-   Hinglish in Latin script.
-   Code-mixed text.
-   Common spelling variation and transliteration.

Do not assume language detection is perfect. Include an `unknown` or
`mixed` result.

## 14.3 Call-transcript analyser

Initial release should accept text transcripts only.

Later release:

1.  User explicitly chooses an audio file.
2.  Show what processing and external services will be used.
3.  Obtain consent before upload.
4.  Transcribe using a speech-to-text provider or locally hosted model.
5.  Delete the audio after the configured processing window unless
    retention is explicitly requested.
6.  Analyse transcript using the message/tactic engine.
7.  Clearly distinguish transcript-derived signals from verified caller
    identity.

Do not claim to identify a caller or prove that a voice is genuine from
transcript analysis.

## 14.4 Email analyser

-   Parse `.eml` safely.
-   Extract headers and sender domains.
-   Inspect SPF, DKIM and DMARC results when present.
-   Detect display-name spoofing and suspicious reply-to differences.
-   Extract URLs and attachment metadata.
-   Do not execute attachments.
-   Do not download remote attachments automatically.
-   Treat header authentication as one signal, not a guarantee of
    legitimacy.

## 14.5 QR scanner

-   Decode the QR payload locally where possible.
-   Show the decoded destination before navigation.
-   Submit the URL to the normal URL scanner.
-   Never automatically open the QR destination.

------------------------------------------------------------------------

# 15. Security architecture and threat model

TrustLens is itself a security-sensitive application. It must not become
a tool that attackers can abuse.

## 15.1 Main threats

  -----------------------------------------------------------------------
  Threat                              Required mitigation
  ----------------------------------- -----------------------------------
  SSRF through submitted URLs         No arbitrary fetches; isolated
                                      inspection service

  Prompt injection                    Treat content as untrusted; bounded
                                      evidence-only prompts

  API abuse                           Rate limits, quotas and abuse
                                      monitoring

  Secret leakage                      Server-side secrets; no secrets in
                                      Vite variables

  Malicious files                     Type/size validation, sandboxing,
                                      no execution

  Database exposure                   Least privilege, TLS, RLS where
                                      applicable

  Cross-user data leakage             Per-user authorization and cache
                                      isolation

  Model poisoning                     Reviewed feedback, provenance and
                                      controlled retraining

  False positives                     Evaluation, calibrated thresholds
                                      and appeal feedback

  Provider outage                     Timeouts, circuit breakers and
                                      graceful degradation

  Log leakage                         Redaction and minimal structured
                                      logs

  Dependency compromise               Lockfiles, dependency scanning and
                                      updates
  -----------------------------------------------------------------------

## 15.2 URL inspection safety

If active inspection is eventually required, the isolated inspection
worker must:

-   Resolve DNS in a controlled way.
-   Block private, loopback, link-local and reserved IP ranges.
-   Re-check every redirect target.
-   Defend against DNS rebinding.
-   Restrict protocols and ports.
-   Enforce response size and time limits.
-   Disable access to cloud metadata endpoints.
-   Run without privileged credentials.
-   Avoid downloading or executing content.
-   Keep inspection network access separate from the database network.

## 15.3 Secrets

Suggested server-side environment variables:

``` env
DATABASE_URL=
OPENROUTER_API_KEY=
OPENROUTER_MODEL=
URLHAUS_AUTH_KEY=
VIRUSTOTAL_API_KEY=
MODEL_INFERENCE_URL=
MODEL_INFERENCE_TOKEN=
REDIS_URL=
APP_ENV=production
```

These are examples, not values to commit. Keep `.env` out of Git. Only
public, non-secret frontend configuration may use a `VITE_` prefix.

------------------------------------------------------------------------

# 16. Repository structure

``` text
Trustlens-AI/
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── routes/
│   │   ├── components/
│   │   ├── features/
│   │   │   ├── url-scanner/
│   │   │   ├── message-scanner/
│   │   │   ├── call-analyzer/
│   │   │   ├── email-analyzer/
│   │   │   ├── qr-scanner/
│   │   │   ├── dashboard/
│   │   │   └── history/
│   │   ├── services/
│   │   ├── hooks/
│   │   ├── schemas/
│   │   ├── types/
│   │   ├── i18n/
│   │   └── styles/
│   ├── public/
│   ├── package.json
│   └── vite.config.ts
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   └── schemas/
│   │   ├── core/
│   │   │   ├── logging.py
│   │   │   ├── exceptions.py
│   │   │   └── security.py
│   │   ├── engines/
│   │   │   ├── orchestrator.py
│   │   │   ├── url_engine.py
│   │   │   ├── message_engine.py
│   │   │   ├── call_engine.py
│   │   │   ├── email_engine.py
│   │   │   └── risk_engine.py
│   │   ├── detectors/
│   │   │   ├── rules/
│   │   │   ├── url_features.py
│   │   │   └── classifiers.py
│   │   ├── intelligence/
│   │   │   ├── base.py
│   │   │   ├── urlhaus.py
│   │   │   ├── virustotal.py
│   │   │   └── web_risk.py
│   │   ├── ai/
│   │   │   ├── providers/
│   │   │   ├── prompts/
│   │   │   ├── schemas.py
│   │   │   └── service.py
│   │   ├── database/
│   │   ├── repositories/
│   │   └── services/
│   ├── tests/
│   └── requirements.txt
│
├── ml/
│   ├── data/
│   │   ├── manifests/
│   │   ├── raw/              # ignored by Git
│   │   ├── processed/        # ignored by Git
│   │   └── annotations/
│   ├── src/
│   │   ├── ingestion/
│   │   ├── cleaning/
│   │   ├── labelling/
│   │   ├── features/
│   │   ├── training/
│   │   ├── evaluation/
│   │   └── calibration/
│   ├── configs/
│   ├── reports/
│   └── model_cards/
│
├── model_artifacts/          # external storage or ignored by Git
├── docs/
│   ├── architecture.md
│   ├── threat-model.md
│   ├── data-policy.md
│   ├── model-card-template.md
│   ├── api-contract.md
│   └── deployment-vercel.md
│
├── scripts/
├── .github/
│   └── workflows/
├── .env.example
├── .gitignore
├── vercel.json               # only after deployment spike validates routing
├── README.md
└── LICENSE
```

------------------------------------------------------------------------

# 17. Testing and quality gates

## 17.1 Backend tests

-   Request validation.
-   URL parser edge cases.
-   Rule engine unit tests.
-   ML inference contract tests.
-   Provider adapter mocks.
-   Provider timeout and rate-limit behaviour.
-   Risk-fusion determinism.
-   LLM schema validation.
-   Database permission tests.
-   Privacy and retention tests.
-   SSRF regression tests.

## 17.2 Frontend tests

-   Scanner form validation.
-   Loading and error states.
-   Report rendering.
-   Language switching.
-   Accessibility.
-   API-unavailable handling.
-   No secrets in production bundle.

## 17.3 Model tests

-   Dataset leakage checks.
-   Label quality checks.
-   Class imbalance checks.
-   Precision/recall and PR-AUC.
-   Calibration.
-   Language-specific metrics.
-   Hard-negative tests.
-   Time-separated evaluation.
-   Inference latency and memory.

## 17.4 Release gates

A model must not be promoted because it merely completed training.
Require:

-   Documented data provenance.
-   Reproducible training configuration.
-   Evaluation report.
-   No train/test campaign leakage.
-   Acceptable false-positive and false-negative rates for intended use.
-   Language-specific limitations documented.
-   Model card completed.
-   Rollback path available.

Thresholds should be selected with a validation process and risk review
rather than invented in advance.

------------------------------------------------------------------------

# 18. Development roadmap

The roadmap is deliberately incremental. Each phase should end with a
working application and tests.

  -----------------------------------------------------------------------
  Phase                   Work                    Deliverable
  ----------------------- ----------------------- -----------------------
  0                       Audit, baseline tests,  Safe foundation
                          migration branch,       
                          Vercel deployment spike 

  1                       React + TypeScript +    New frontend
                          Vite migration          

  2                       FastAPI modularisation  Unified backend
                          and canonical API       
                          schema                  

  3                       Rule engine and         Reliable baseline
                          evidence/risk framework 

  4                       Dataset collection,     Training dataset v0
                          licence review,         
                          annotation guide        

  5                       URL feature model and   First TrustLens ML
                          message classifier      models
                          baselines               

  6                       Threat-intelligence     External intelligence
                          adapters and caching    

  7                       OpenRouter evidence     Hybrid reasoning
                          explanation             

  8                       PostgreSQL, opt-in      Persistent application
                          history and dashboard   

  9                       Model calibration,      Model lifecycle
                          monitoring and          
                          retraining workflow     

  10                      QR and email scanners   Expanded scanner suite

  11                      Audio transcription and Advanced capabilities
                          advanced integrations   

  12                      Security audit, E2E     TrustLens AI 2.0
                          tests and production    
                          release                 
  -----------------------------------------------------------------------

## 18.1 Phase 0 --- Must be completed first

1.  Inspect all files and repository history.
2.  Record the current feature behaviour.
3.  Build representative regression fixtures.
4.  Create a migration branch.
5.  Establish the new folder structure.
6.  Test a minimal React + FastAPI Vercel deployment.
7.  Confirm function routing, bundle size, memory and cold starts.
8.  Confirm database connectivity from Vercel.
9.  Document environment variables and rollback.

## 18.2 Phase 1 --- React migration

-   Rebuild the current interface.
-   Preserve English and Hindi.
-   Preserve theme preferences.
-   Implement scanner forms and result components.
-   Add API client and typed response schemas.
-   Do not introduce new ML logic into the frontend.

Acceptance: all existing scanner workflows function against the new API.

## 18.3 Phase 2 --- Backend foundation

-   Split the existing analyzer into modules.
-   Implement the canonical response schema.
-   Implement orchestrator and risk engine.
-   Add versioned endpoints.
-   Add structured logs and request IDs.
-   Add tests for existing rule behaviour.

Acceptance: all scanner requests use the same backend analysis pipeline.

## 18.4 Phase 3--5 --- Actual intelligence and ML

-   Build the dataset manifests and annotation policy.
-   Train URL baseline models.
-   Fine-tune multilingual message classifiers.
-   Evaluate on held-out and time-separated data.
-   Publish model cards and version metadata.
-   Serve small models only where Vercel function constraints permit.
-   Put larger models behind a dedicated inference endpoint.

Acceptance: the application uses at least one
TrustLens-trained/evaluated classifier, not just an external LLM.

## 18.5 Phase 6--9 --- Production intelligence

-   Add threat-intelligence providers.
-   Add OpenRouter reasoning with structured outputs.
-   Add PostgreSQL and opt-in history.
-   Add calibration and monitoring.
-   Add model rollback and provider fallback.
-   Verify privacy and retention.

Acceptance: a report can explain which evidence came from rules, which
from a TrustLens model, which from external intelligence and which text
was generated by the LLM.

## 18.6 Phase 10--12 --- Expansion and release

-   QR scanner.
-   Email analysis.
-   Audio transcription after consent and privacy design.
-   Security audit.
-   End-to-end tests.
-   Documentation.
-   Production deployment and release tagging.

------------------------------------------------------------------------

# 19. Suggested team/AI-agent workflow

Use separate workstreams with clear interfaces. Even if one developer or
coding agent performs all work, keep the responsibilities separate.

  Workstream            Responsibility
  --------------------- --------------------------------------------------
  Architecture          Contracts, module boundaries and decisions
  Frontend              React pages, components and accessibility
  Backend               FastAPI routes, schemas and orchestration
  ML/Data               Dataset, training, evaluation and model cards
  Threat Intelligence   Provider adapters, caching and provenance
  Security/QA           Threat model, tests, privacy and release gates
  Deployment            Vercel configuration, environment and monitoring

## 19.1 Implementation sequence for coding agents

1.  Read the architecture and existing repository before editing.
2.  Report the files and dependencies that will change.
3.  Implement one milestone only.
4.  Run tests and builds.
5.  Review the diff for accidental deletions and secrets.
6.  Update documentation.
7.  Commit only after the milestone passes.
8.  Never fabricate test results or claim a deployment succeeded without
    checking it.

## 19.2 Definition of done for every task

-   Code is implemented.
-   Unit/integration tests are added.
-   Lint/type checks pass where applicable.
-   No secret or sensitive dataset is committed.
-   API contract is updated if changed.
-   Error and fallback behaviour is tested.
-   Documentation is updated.
-   Deployment impact is understood.

------------------------------------------------------------------------

# 20. Cost-aware implementation

The project should be designed to work with a low initial budget,
without assuming every provider has a permanent free tier.

  -----------------------------------------------------------------------
  Component                           Cost-aware starting approach
  ----------------------------------- -----------------------------------
  Frontend/API                        Vercel, within current plan limits

  Database                            Managed PostgreSQL free/low tier,
                                      subject to current limits

  URL ML                              Train locally; serve a compact
                                      model

  Message ML                          Start with a compact pretrained
                                      encoder and a small inference
                                      endpoint

  LLM                                 OpenRouter with a low-cost
                                      configurable model

  Threat feeds                        Community/free tiers only where
                                      permitted

  Cache                               Add managed Redis only when needed

  Training                            Local machine or available
                                      notebook/GPU

  Monitoring                          Structured logs and basic usage
                                      metrics first
  -----------------------------------------------------------------------

### Cost controls

-   Set per-user and per-IP quotas.
-   Cache public reputation lookups.
-   Use a cheap model for routine explanation and reserve larger models
    for ambiguous cases.
-   Keep deterministic checks available when LLM budget is exhausted.
-   Set token and request limits.
-   Track cost per completed scan.
-   Avoid storing unnecessary user content.
-   Do not make paid threat-intelligence calls for every request if a
    cache or local rule can answer the question.

------------------------------------------------------------------------

# 21. Monitoring and model lifecycle

A real model requires maintenance after release.

Monitor:

-   Request volume and latency.
-   API error rates.
-   Provider timeouts and quotas.
-   Model inference latency.
-   Risk-category distribution.
-   Feedback distribution.
-   False-positive reports.
-   Language-specific performance.
-   Model version usage.
-   Cost per scan.

Do not automatically retrain from raw user feedback. Feedback should
enter a review queue, be privacy-filtered, labelled, checked for
duplicates and poisoning, then added to a future dataset version.

## 21.1 Model release workflow

``` mermaid
flowchart LR
    A[Dataset version] --> B[Training run]
    B --> C[Evaluation]
    C --> D[Model card and approval]
    D --> E[Staging deployment]
    E --> F[Shadow evaluation]
    F --> G[Canary release]
    G --> H[Production model]
    H --> I[Monitoring]
    I --> J[Rollback or next dataset]
```

------------------------------------------------------------------------

# 22. Definition of TrustLens AI 2.0

The 2.0 release is ready only when:

-   [ ] React + TypeScript frontend is deployed on Vercel.
-   [ ] FastAPI API is deployed and routed correctly on Vercel.
-   [ ] Existing URL, message and call workflows are preserved.
-   [ ] All scanners use one canonical backend orchestrator.
-   [ ] Unified Pydantic response schemas are in place.
-   [ ] At least one TrustLens-trained and evaluated ML classifier is
    integrated.
-   [ ] Dataset provenance, licences and label policy are documented.
-   [ ] Model evaluation includes false positives and language-specific
    metrics.
-   [ ] Threat-intelligence provider adapters are operational.
-   [ ] Provider outages do not create false "safe" results.
-   [ ] OpenRouter explanations use validated structured output.
-   [ ] LLM output cannot fabricate or override evidence.
-   [ ] PostgreSQL persistence is opt-in and privacy-aware.
-   [ ] API security, SSRF controls and rate limiting are tested.
-   [ ] Frontend, backend, model and end-to-end tests pass.
-   [ ] Vercel environment variables and deployment documentation are
    complete.
-   [ ] Model versioning, monitoring and rollback are documented.

------------------------------------------------------------------------

# 23. Final recommended implementation order

The most important strategic decision is to **build the data and
evaluation foundation before attempting to build a sophisticated
model**.

Recommended first milestone:

1.  Audit and preserve the current repository.
2.  Validate a minimal React + FastAPI deployment on Vercel.
3.  Migrate the frontend to React + TypeScript.
4.  Refactor FastAPI into a single analysis orchestrator.
5.  Define the canonical evidence/report schema.
6.  Add tests and a labelled evaluation fixture set.
7.  Build the first URL classifier baseline.
8.  Build the first multilingual message classifier baseline.
9.  Integrate threat intelligence.
10. Add OpenRouter as the explanation/reasoning layer.
11. Add database, dashboard and model lifecycle.
12. Expand scanners and release.

## Final architecture decision

**TrustLens AI 2.0 = Rules + TrustLens-trained ML + Threat
Intelligence + LLM Reasoning + Evidence-based Risk Fusion.**

-   Rules detect known patterns transparently.
-   TrustLens models learn patterns from labelled data.
-   Threat intelligence supplies external reputation evidence.
-   The LLM explains context and uncertainty.
-   Risk fusion combines evidence under a documented policy.
-   Evaluation and feedback improve future model versions.

The goal is not to claim that TrustLens can detect every scam. The goal
is to build a transparent, measurable and continuously improvable threat
intelligence system that helps users make safer decisions.

------------------------------------------------------------------------

# 24. Reference documentation

Use official documentation and verify current plan limits and API terms
before implementation.

### Vercel

-   [Python Runtime](https://vercel.com/docs/functions/runtimes/python)
-   [FastAPI on
    Vercel](https://vercel.com/docs/frameworks/backend/fastapi)
-   [Function Limits](https://vercel.com/docs/functions/limitations)
-   [Function
    Configuration](https://vercel.com/docs/functions/configuring-functions)
-   [Function
    Duration](https://vercel.com/docs/functions/configuring-functions/duration)

### Threat intelligence

-   [URLhaus API](https://urlhaus.abuse.ch/api/)
-   [VirusTotal API](https://docs.virustotal.com/reference/overview)
-   [Google Web Risk](https://cloud.google.com/web-risk/docs)

### AI and model development

-   [OpenRouter API documentation](https://openrouter.ai/docs)
-   [Hugging Face
    Transformers](https://huggingface.co/docs/transformers/index)
-   [LightGBM documentation](https://lightgbm.readthedocs.io/)
-   [scikit-learn model
    evaluation](https://scikit-learn.org/stable/modules/model_evaluation.html)

### Backend and frontend

-   [FastAPI](https://fastapi.tiangolo.com/)
-   [Pydantic](https://docs.pydantic.dev/)
-   [React](https://react.dev/)
-   [Vite](https://vite.dev/)
-   [TanStack Query](https://tanstack.com/query/latest)
-   [Alembic](https://alembic.sqlalchemy.org/)

------------------------------------------------------------------------

**Document end --- TrustLens AI 2.0 Architecture Blueprint**
