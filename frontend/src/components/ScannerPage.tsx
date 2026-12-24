import { useEffect, useLayoutEffect, useRef, useState, type ChangeEvent, type FormEvent, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, Link2 } from "lucide-react";
import { Link } from "react-router";
import type { Language } from "../i18n/landingCopy";
import { sharedScanCopy, type ScanFormCopy } from "../i18n/scanCopy";
import { ScanRequestError, type ScanErrorCode } from "../services/analysis";
import "../styles/scanner.css";

type ScanState<Report> =
  | { status: "idle" | "loading" }
  | { status: "error"; code: ScanErrorCode }
  | { status: "complete"; report: Report };

type Field = {
  type: "url" | "text";
  maxLength: number;
  requiredError: ScanErrorCode;
  lengthError: ScanErrorCode;
};

const validationErrors = new Set<ScanErrorCode>([
  "url_required", "invalid_url", "url_too_long", "message_required", "message_too_long",
  "transcript_required", "transcript_too_long", "request_too_large",
  "email_required", "email_too_long", "invalid_email", "qr_required", "qr_too_long",
]);

export function ScannerPage<Report>({ title, language, copy, field, sideBySide, check, renderReport, fileInput, afterForm }: {
  title: string;
  language: Language;
  copy: ScanFormCopy;
  field: Field;
  sideBySide?: boolean;
  check: (value: string, signal: AbortSignal) => Promise<Report>;
  renderReport: (report: Report) => ReactNode;
  fileInput?: { label: string; accept: string; error: string; read: (file: File) => Promise<string> };
  afterForm?: ReactNode;
}) {
  const labels = sharedScanCopy[language];
  const [inputValue, setInputValue] = useState("");
  const [scan, setScan] = useState<ScanState<Report>>({ status: "idle" });
  const [fileStatus, setFileStatus] = useState<"idle" | "reading" | "error">("idle");
  const input = useRef<HTMLInputElement | HTMLTextAreaElement>(null);
  const request = useRef<AbortController | null>(null);
  const pending = scan.status === "loading" || fileStatus === "reading";
  const canSubmit = !pending && fileStatus !== "error";
  const fieldInvalid = scan.status === "error" && validationErrors.has(scan.code);
  const multiline = field.type === "text";

  useLayoutEffect(() => {
    document.title = `TrustLens AI — ${title}`;
  }, [title]);

  useEffect(() => () => request.current?.abort(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (request.current || !canSubmit) return;

    const value = inputValue.trim();
    if (!value || Array.from(value).length > field.maxLength) {
      setScan({ status: "error", code: value ? field.lengthError : field.requiredError });
      input.current?.focus();
      return;
    }

    const controller = new AbortController();
    request.current = controller;
    setScan({ status: "loading" });
    try {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(10_000)]);
      const report = await check(value, signal);
      if (!controller.signal.aborted) setScan({ status: "complete", report });
    } catch (error) {
      if (!controller.signal.aborted) {
        const code = error instanceof ScanRequestError ? error.code : "service_unavailable";
        setScan({ status: "error", code });
        if (validationErrors.has(code)) input.current?.focus();
      }
    } finally {
      request.current = null;
    }
  }

  async function importFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !fileInput || pending) return;
    setScan({ status: "idle" });
    setFileStatus("reading");
    try {
      setInputValue(await fileInput.read(file));
      setFileStatus("idle");
      input.current?.focus();
    } catch {
      setFileStatus("error");
    }
  }

  const fieldProps = {
    ref: (node: HTMLInputElement | HTMLTextAreaElement | null) => { input.current = node; },
    id: "scan-input",
    autoComplete: "off",
    autoCapitalize: "off",
    spellCheck: false,
    required: true,
    placeholder: copy.placeholder,
    readOnly: pending,
    "aria-invalid": fieldInvalid,
    "aria-describedby": fieldInvalid ? "scan-input-help scan-error" : "scan-input-help",
    value: inputValue,
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      setInputValue(event.target.value);
      if (fileStatus === "error") setFileStatus("idle");
      if (scan.status !== "idle") setScan({ status: "idle" });
    },
  };

  return (
    <main className={`container scan-layout${sideBySide ? " scan-layout--split" : ""}`} id="main-content" tabIndex={-1}>
      <div className="scan-intro">
        <Link className="scan-back" to="/#scanners">
          <ArrowLeft size={16} aria-hidden="true" />
          {labels.back}
        </Link>
        <h1>{title}</h1>
        <p>{copy.intro}</p>
      </div>

      <div className="scan-columns">
        <section className="scan-panel" aria-labelledby="scan-form-title">
          <h2 id="scan-form-title">{copy.formHeading}</h2>
          <form className={multiline ? "scan-form scan-form--multiline" : "scan-form"} onSubmit={submit} method="post" noValidate>
            <label htmlFor="scan-input">{copy.label}</label>
            <div className="scan-field" data-invalid={fieldInvalid}>
              {multiline ? <textarea {...fieldProps} dir="auto" rows={7} autoCorrect="off" /> : (
                <>
                  <Link2 size={20} aria-hidden="true" />
                  <input {...fieldProps} type="text" inputMode="url" dir="ltr" />
                </>
              )}
            </div>
            <p id="scan-input-help" className="scan-help">{copy.help}</p>
            {fileInput && (
              <div className="scan-file">
                <label htmlFor="scan-file">{fileInput.label}</label>
                <input id="scan-file" type="file" accept={fileInput.accept} onChange={importFile} disabled={pending}
                  aria-invalid={fileStatus === "error"} aria-describedby={fileStatus === "error" ? "scan-file-error" : undefined} />
                {fileStatus === "reading" && <p className="scan-help" role="status">{labels.readingFile}</p>}
                {fileStatus === "error" && <p id="scan-file-error" className="scan-error" role="alert">{fileInput.error}</p>}
              </div>
            )}
            {scan.status === "error" && (
              <p id="scan-error" className="scan-error" role="alert">
                {scan.code === "rate_limited" ? labels.rateLimited : copy.errors[scan.code] ?? copy.errors.invalid_request}
              </p>
            )}
            <div className="scan-form__actions">
              <p className="scan-help">{copy.privacy}</p>
              <button type="submit" className="primary-link" aria-disabled={!canSubmit}>
                {copy.submit}
                <ArrowRight size={17} aria-hidden="true" />
              </button>
            </div>
          </form>
          {afterForm}
        </section>

        {scan.status === "complete" ? renderReport(scan.report) : (
          <section className="scan-panel scan-placeholder" aria-labelledby="report-title">
            <h2 id="report-title">{labels.result}</h2>
            <p role="status">{scan.status === "loading" ? copy.loading : copy.waiting}</p>
          </section>
        )}
      </div>
    </main>
  );
}
