import { useEffect, useLayoutEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import { ArrowLeft, ArrowRight } from "lucide-react";
import { Link } from "react-router";
import { audioIntakeCopy } from "../i18n/audioIntakeCopy";
import type { Language } from "../i18n/landingCopy";
import { sharedScanCopy, sharedTextReportCopy } from "../i18n/scanCopy";
import { checkAudioIntake, type AudioIntakeReport } from "../services/audioIntake";
import { ScanRequestError, type ScanErrorCode } from "../services/analysis";
import "../styles/scanner.css";

type ScanState =
  | { status: "idle" | "loading" }
  | { status: "error"; code: ScanErrorCode }
  | { status: "complete"; report: AudioIntakeReport };

const validationErrors = new Set<ScanErrorCode>([
  "consent_required", "audio_required", "audio_empty", "audio_too_large", "audio_unsupported", "request_too_large",
]);

function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KiB` : `${(bytes / (1024 * 1024)).toFixed(2)} MiB`;
}

export function AudioIntakePage({ language }: { language: Language }) {
  const copy = audioIntakeCopy[language];
  const labels = sharedScanCopy[language];
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [scan, setScan] = useState<ScanState>({ status: "idle" });
  const fileInput = useRef<HTMLInputElement>(null);
  const consentInput = useRef<HTMLInputElement>(null);
  const request = useRef<AbortController | null>(null);
  const pending = scan.status === "loading";
  const fieldInvalid = scan.status === "error" && validationErrors.has(scan.code);

  useLayoutEffect(() => {
    document.title = `TrustLens AI — ${copy.pageTitle}`;
  }, [copy.pageTitle]);

  useEffect(() => () => request.current?.abort(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (request.current || pending) return;

    if (!consent) {
      setScan({ status: "error", code: "consent_required" });
      consentInput.current?.focus();
      return;
    }
    if (!file) {
      setScan({ status: "error", code: "audio_required" });
      fileInput.current?.focus();
      return;
    }

    const controller = new AbortController();
    request.current = controller;
    setScan({ status: "loading" });
    try {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10_000)]);
      const report = await checkAudioIntake(file, consent, signal);
      if (!controller.signal.aborted) setScan({ status: "complete", report });
    } catch (error) {
      if (!controller.signal.aborted) {
        const code = error instanceof ScanRequestError ? error.code : "service_unavailable";
        setScan({ status: "error", code });
        if (validationErrors.has(code)) {
          (code === "consent_required" ? consentInput : fileInput).current?.focus();
        }
      }
    } finally {
      request.current = null;
    }
  }

  function onFileChange(event: ChangeEvent<HTMLInputElement>) {
    setFile(event.target.files?.[0] ?? null);
    if (scan.status !== "idle") setScan({ status: "idle" });
  }

  function onConsentChange(event: ChangeEvent<HTMLInputElement>) {
    setConsent(event.target.checked);
    if (scan.status === "error") setScan({ status: "idle" });
  }

  return (
    <main className="container scan-layout" id="main-content" tabIndex={-1}>
      <div className="scan-intro">
        <Link className="scan-back" to="/#scanners">
          <ArrowLeft size={16} aria-hidden="true" />
          {copy.back}
        </Link>
        <h1>{copy.pageTitle}</h1>
        <p>{copy.intro}</p>
        <p className="scan-error" role="note">{copy.unavailableTitle}. {copy.unavailableDetail}</p>
      </div>

      <div className="scan-columns">
        <section className="scan-panel" aria-labelledby="audio-form-title">
          <h2 id="audio-form-title">{copy.formHeading}</h2>
          <form className="scan-form" onSubmit={submit} method="post" noValidate>
            <label htmlFor="audio-file">{copy.fileLabel}</label>
            <div className="scan-file">
              <input
                ref={fileInput}
                id="audio-file"
                type="file"
                accept=".wav,.mp3,.ogg,.oga,.opus,.flac,.m4a,.mp4,.webm,audio/*"
                disabled={pending}
                onChange={onFileChange}
                aria-invalid={fieldInvalid}
                aria-describedby="audio-help"
              />
            </div>
            <p id="audio-help" className="scan-help">{copy.help}</p>
            <div className="scan-consent">
              <label htmlFor="audio-consent">
                <input
                  ref={consentInput}
                  id="audio-consent"
                  type="checkbox"
                  checked={consent}
                  disabled={pending}
                  onChange={onConsentChange}
                  aria-invalid={scan.status === "error" && scan.code === "consent_required"}
                />
                <span>{copy.consentLabel}</span>
              </label>
              <p className="scan-help">{copy.consentHelp}</p>
            </div>
            {scan.status === "error" && (
              <p className="scan-error" role="alert">
                {copy.errors[scan.code] ?? (scan.code === "rate_limited" ? labels.rateLimited : copy.errors.invalid_request)}
              </p>
            )}
            <div className="scan-form__actions">
              <p className="scan-help">{copy.privacy}</p>
              <button type="submit" className="primary-link" aria-disabled={pending}>
                {copy.submit}
                <ArrowRight size={17} aria-hidden="true" />
              </button>
            </div>
          </form>
        </section>

        {scan.status === "complete" ? (
          <section className="scan-panel scan-report" aria-labelledby="audio-result-title">
            <div>
              <h2 id="audio-result-title">{copy.resultHeading}</h2>
              <p className="scan-status" data-status="not_available">{copy.unavailableTitle}</p>
              <p role="status">{scan.report.transcription.detail[language]}</p>
            </div>
            <div className="scan-report__group">
              <h3>{copy.validationHeading}</h3>
              <dl className="scan-report__meta">
                <div>
                  <dt>{copy.formatLabel}</dt>
                  <dd>{scan.report.validation.format.toUpperCase()}</dd>
                </div>
                <div>
                  <dt>{copy.sizeLabel}</dt>
                  <dd>{formatSize(scan.report.validation.size_bytes)}</dd>
                </div>
                <div>
                  <dt>{labels.checkedAt}</dt>
                  <dd>{new Date(scan.report.created_at).toLocaleString()}</dd>
                </div>
              </dl>
              <p className="scan-help">{copy.consentConfirmed}</p>
            </div>
            <CheckList
              title={sharedTextReportCopy[language].checks}
              checks={scan.report.checks}
              language={language}
              statusLabels={labels.status}
            />
            <div className="scan-report__group">
              <h3>{copy.limitationsHeading}</h3>
              <ul className="scan-notes">{scan.report.limitations.map((item, index) => <li key={index}>{item[language]}</li>)}</ul>
            </div>
            <div className="scan-report__group">
              <h3>{copy.recommendationsHeading}</h3>
              <ul className="scan-notes">{scan.report.recommendations.map((item, index) => <li key={index}>{item[language]}</li>)}</ul>
              <Link className="scan-back" to="/scan/call">{copy.openTranscriptScanner}<ArrowRight size={16} aria-hidden="true" /></Link>
            </div>
          </section>
        ) : (
          <section className="scan-panel scan-placeholder" aria-labelledby="audio-result-title">
            <h2 id="audio-result-title">{copy.resultHeading}</h2>
            <p role="status">{scan.status === "loading" ? copy.loading : copy.waiting}</p>
          </section>
        )}
      </div>
    </main>
  );
}

function CheckList({ title, checks, language, statusLabels }: {
  title: string;
  checks: AudioIntakeReport["checks"];
  language: Language;
  statusLabels: Record<AudioIntakeReport["checks"][number]["status"], string>;
}) {
  const content: ReactNode = checks.map((check) => (
    <div key={check.name}>
      <dt>
        <span>{check.title[language]}</span>
        <span className="scan-status" data-status={check.status}>{statusLabels[check.status]}</span>
      </dt>
      <dd>{check.detail[language]}</dd>
    </div>
  ));
  return (
    <div className="scan-report__group">
      <h3>{title}</h3>
      <dl className="scan-checks">{content}</dl>
    </div>
  );
}
