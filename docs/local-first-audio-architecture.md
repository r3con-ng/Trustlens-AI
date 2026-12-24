# Local-first audio intake, transcription, and threat analysis

Target architecture for strictly free, local-first audio handling in TrustLens, plus the
scope and disclosures for **milestone 1**, which is implemented now.

**Scope boundary:** milestone 1 validates an audio *container* with explicit consent and
reports that transcription is unavailable. It does **not** decode, listen to, transcribe,
or score any recorded audio. There is no bundled model, no model download, no paid API,
and no fabricated transcript. Threat analysis continues to run only on text the user
types or pastes into the existing call-transcript scanner.

## 1. Target architecture (future milestones)

```mermaid
flowchart TD
  U[User selects an audio file on their device] --> C1[Consent 1: in-memory format validation]
  C1 --> V[Bounded container signature and size validation]
  V -->|rejected| E[Coded error; no storage]
  V -->|accepted| C2[Consent 2: download named free model; show size, licence, SHA-256]
  C2 --> D[User-initiated weight download to local cache; checksum verified]
  D --> C3[Consent 3: run local speech-to-text on this device]
  C3 --> ASR[Local ASR: whisper.cpp / faster-whisper; no cloud ASR]
  ASR -->|model missing, checksum failure, decode error, timeout| NA[Status: not_available; no transcript]
  ASR -->|success| R[User reviews and redacts transcript]
  R --> C4[Consent 4: submit reviewed text to existing call-transcript scanner]
  C4 --> T[Existing analyze_call_transcript engine]
  T --> O[Evidence report: Suspicious or Inconclusive; no audio-derived score]
```

Every consent is separate, explicit, and off by default. A refusal at any stage stops the
pipeline; later stages never run implicitly. Optional saved report history and optional
evidence explanation remain separate opt-ins on the text scanner and never receive audio.

### Strictly free rule

- Only free/open-source software and open-weight models with redistributable licences
  (for example whisper.cpp, MIT; CTranslate2/faster-whisper, Apache-2.0; OpenAI Whisper
  weights, MIT) are candidates. Licences and checksums must be verified for the exact
  artifact revision before any download.
- No paid ASR or LLM API, no `:free`-tier proxy workaround for audio, no cloud
  transcription endpoint, no `trust_remote_code` execution, and no undisclosed telemetry.
- "Strictly free" describes model/software licences and the absence of paid inference
  APIs. **It does not mean zero infrastructure cost**: hosting on a paid cloud plan still
  incurs compute/storage/egress charges. Zero marginal inference cost requires running on
  hardware the user already owns or controls.

## 2. Disclosures

### 2.1 Model download

No model is downloaded, bundled, or fetched by milestone 1. When local ASR is introduced:

| Open-weight option | Approximate download size | Licence (verify exact revision) |
| --- | --- | --- |
| Whisper `tiny` (GGML/int8) | ~75 MB | MIT weights, MIT runtime |
| Whisper `base` (GGML/int8) | ~142 MB | MIT weights, MIT runtime |
| Whisper `small` (GGML/int8) | ~466 MB | MIT weights, MIT runtime |
| Whisper `medium` / `large-v3` | ~1.5 GB / ~3.1 GB | MIT weights, MIT runtime |

- Download is a deliberate user action after a consent screen that states the model name,
  licence, size, storage location, and SHA-256 digest. No background or silent download
  and no automatic model switching.
- Fetch weight files only from a pinned revision; verify SHA-256 before loading; refuse
  mismatches. Keep weights outside the web root, excluded from git and deployment bundles,
  and provide a documented removal step.
- `tiny`/`base` are generally too weak for reliable Hindi/Hinglish transcription; `small`
  or larger and language-specific evaluation are required before any user-facing claim.

### 2.2 Compute

Approximate local requirements (validate on target hardware before shipping):

| Model | RAM (int8) | Typical CPU speed | Notes |
| --- | --- | --- | --- |
| `tiny` | ~0.5 GB | faster than realtime | Low accuracy on Indian languages |
| `base` | ~0.8–1.5 GB | ~1–3x realtime on 4 modern cores | Short clips only |
| `small` | ~2–3 GB | ~3–8x realtime on CPU | Baseline candidate for Hindi/Hinglish |
| `medium` / `large` | ~4 GB+ / ~8 GB+ | impractical on typical CPU | Optional local GPU (2–8 GB VRAM) |

- CPU inference uses significant battery and can throttle phones/laptops. Browser WASM
  or WebGPU inference is slower and constrained by per-tab memory; it must not be assumed
  to work on low-end devices.
- Long recordings need local chunking, explicit progress and cancellation, a per-clip
  duration cap, and bounded temporary PCM buffers. Decoded audio buffers are discarded
  immediately after transcription.
- Transcription latency and accuracy depend on language, noise, overlap, and accents.
  No word-error-rate or Hindi/Hinglish accuracy claim is made for this milestone.

### 2.3 Privacy

Milestone 1 data flow (exact):

1. The browser inspects only `File.size` and the extension, replaces the original filename
   with `recording<ext>`, and posts the bytes to the same-origin `/api/v1/audio/intake`
   endpoint only after the consent checkbox is ticked. No `URL.createObjectURL`, no
   `<audio>` playback, no WebAudio decoding, and no microphone permission
   (`Permissions-Policy` already sets `microphone=()`).
2. The API enforces a 4 MiB file / 4 MiB + 64 KiB request-body cap, reads at most 64 KiB
   into memory for container-signature detection, discards the remaining bytes in bounded
   chunks, and closes the upload. It never decodes, transcribes, stores, or echoes audio
   or the original filename.
3. The response is `Cache-Control: no-store`, contains only format, byte count, consent,
   status, and localized prose, and contains **no assessment or risk score derived from
   audio**. Logs record only `request_id`, format, byte count, and whether text was
   supplied.
4. **Server-side caveat:** Starlette's multipart parser can briefly spool uploads larger
   than 1 MiB to OS temporary storage before the handler closes and deletes them. For a
   strict "bytes never touch disk" guarantee, use a local-only browser/worker pipeline;
   this milestone does not claim that stronger guarantee on hosted deployments.

Future local ASR keeps audio on the user's device or on a user-controlled local service
bound to `127.0.0.1`. Only a **user-reviewed, redacted transcript** is submitted to the
existing text scanner if the user explicitly opts in. Audio is never saved to report
history. TrustLens does not perform speaker identification, voice biometrics, emotion
recognition, or automatic threat scoring on audio.

### 2.4 Hosting limitations

The current production target is Vercel (`vercel.json`):

- Serverless functions have `maxDuration: 30` seconds, a 4.5 MB request-body cap,
  ephemeral storage, no GPU, cold starts, and constrained memory. Model weights cannot be
  persisted across invocations; the repository does not bundle weights in
  `includeFiles`.
- This is why the milestone caps audio files at 4 MiB (4 MiB + 64 KiB multipart overhead
  is below the 4.5 MB cap) and refuses server-side transcription on both local and hosted
  deployments. Running Whisper in a hosted serverless function would neither be
  local-first nor reliably free, and would depend on paid host resources.
- Local-first ASR therefore belongs on the user's machine (in-browser or a local
  companion process) or on an explicitly self-hosted worker with persistent storage and
  documented hardware. Any hosted deployment still has its own pricing, retention, and
  data-handling obligations that must be disclosed separately.

## 3. Milestone 1 contract

| Property | Behavior |
| --- | --- |
| Endpoint | `POST /api/v1/audio/intake` (`multipart/form-data`, fields `consent`, `audio`, optional `transcript`) |
| Consent | `consent=true` required; missing/invalid returns `422 consent_required` before any file bytes are inspected |
| Formats | WAV, MP3 (ID3 or MPEG frame), OGG (Opus/Vorbis/FLAC), FLAC, M4A/MP4 (`ftyp`), WebM (EBML + audio codec ID) |
| Validation | Container magic bytes, extension/MIME agreement, 64 B minimum, 4 MiB maximum; no codec decoding |
| Transcription | Always `status: "not_available"` with bilingual detail; never synthesized |
| Threat analysis | Existing `analyze_call_transcript` runs **only** on an optional human-supplied `transcript`; its report is returned in `transcript_analysis` with its own assessment |
| External calls | None from this endpoint: no DNS/HTTP, no OpenRouter, no URLhaus per-file query, no history save |
| Capabilities | `GET /api/v1/capabilities` reports `audio_transcription: "not_available"` |
| UI | `/scan/audio`, linked from `/scan/call`; bilingual (English/Hindi), explicit consent checkbox, unavailable notice, link to paste a transcript |

Graceful failure codes: `consent_required`, `audio_required`, `audio_empty`,
`audio_too_large`, `audio_unsupported`, `transcript_required`,
`transcript_too_long`, `request_too_large`, `invalid_request`,
`service_unavailable`. A recognisable header alone does not prove playable audio; codec
validation is explicitly deferred to a future local decoder milestone.

## 4. Verification

Backend tests in `backend/tests/test_audio_intake.py` cover consent gating, all six
container signatures, malformed/polyglot/oversized files, strict form contract,
`413` body limit, no-network behavior, no-store headers, no private text/bytes echo,
capability disclosure, and reuse of the existing transcript analyzer on supplied text.
Browser tests in `frontend/tests/audio-intake.spec.ts` cover consent enforcement,
generic filename rewriting, unavailable transcription display without a fake assessment,
unsupported extensions, and client-side size rejection. Existing backend and browser
suites remain the acceptance gate.

Future milestones require independent evaluation on consented Hindi/English/Hinglish
speech, local model checksum provenance, resource benchmarks on target devices, and a
security review of any local decoding or companion service before release.
