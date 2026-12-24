import { z } from "zod";
import { readPreference } from "../app/preferences";

const localizedText = z.object({ en: z.string(), hi: z.string() });
export const assessmentSchema = z.enum(["suspicious", "inconclusive"]);
export const scanTypeSchema = z.enum(["url", "message", "call_transcript", "email", "qr"]);
export const scanIdSchema = z.string().regex(/^[0-9a-f]{32}$/);
const evidenceSchema = z.object({
  assessment: assessmentSchema,
  indicators: z.array(z.object({
    id: z.string(),
    title: localizedText,
    severity: z.enum(["low", "medium"]),
    evidence: localizedText,
    source: z.enum(["rule_engine", "urlhaus", "trustlens_model"]).default("rule_engine"),
  })),
});

export const urlTargetSchema = z.object({
  hostname: z.string().min(1),
  port: z.number().int().min(0).max(65535).nullable(),
});

const embeddedUrlSchema = evidenceSchema.extend({ target: urlTargetSchema });

export const reportSchema = evidenceSchema.extend({
  schema_version: z.literal("1.0"),
  scan_id: scanIdSchema,
  scan_type: scanTypeSchema,
  created_at: z.iso.datetime({ offset: true }),
  risk_score: z.number().int().min(0).max(100).nullable(),
  summary: localizedText,
  checks: z.array(z.object({
    name: z.string(),
    title: localizedText,
    status: z.enum(["completed", "partial", "not_applicable", "not_configured", "not_available"]),
    detail: localizedText,
  })),
  recommendations: z.array(localizedText),
  limitations: z.array(localizedText),
  history_status: z.enum(["saved", "unavailable"]).nullish(),
});

export const textScanReportSchema = reportSchema.extend({
  language: z.object({
    primary: z.enum(["en", "hi", "hinglish", "mixed", "unknown"]),
    code_mixed: z.boolean(),
  }),
  embedded_urls: z.array(embeddedUrlSchema),
});

const apiErrorCode = z.enum([
  "invalid_request", "invalid_url", "url_too_long", "message_required", "message_too_long",
  "transcript_required", "transcript_too_long", "email_required", "email_too_long", "invalid_email",
  "qr_required", "qr_too_long", "consent_required", "audio_required", "audio_empty",
  "audio_too_large", "audio_unsupported", "request_too_large", "rate_limited", "history_unavailable",
  "history_unauthorized", "report_not_found", "service_unavailable",
]);
const errorSchema = z.object({ detail: z.object({ code: apiErrorCode }) });

export type ScanReportData = z.infer<typeof reportSchema>;
export type TextScanReportData = z.infer<typeof textScanReportSchema>;
export type UrlTarget = z.infer<typeof urlTargetSchema>;
export type ScanErrorCode = z.infer<typeof apiErrorCode> | "url_required";

export class ScanRequestError extends Error {
  constructor(readonly code: ScanErrorCode) {
    super(code);
  }
}

type ScanInputs = {
  url: { url: string };
  message: { text: string };
  "call-transcript": { transcript: string };
  email: { email: string };
  qr: { payload: string };
};

export function requestScan<Scanner extends keyof ScanInputs, Report>(
  scanner: Scanner,
  payload: ScanInputs[Scanner],
  schema: z.ZodType<Report>,
  signal: AbortSignal,
): Promise<Report> {
  const key = readPreference("saveReports") === "true" ? readPreference("historyKey") : null;
  return requestApi(`/analyze/${scanner}`, schema, {
    method: "POST",
    headers: key ? { Authorization: `Bearer ${key}`, "Content-Type": "application/json" } : { "Content-Type": "application/json" },
    body: JSON.stringify({ ...payload, ...(key ? { save_report: true } : {}),
      ...(readPreference("explanations") === "true" ? { explain: true } : {}),
    }),
    signal,
  });
}

export async function requestApi<Data>(path: string, schema: z.ZodType<Data>, options?: RequestInit): Promise<Data> {
  const response = await fetch(`/api/v1${path}`, {
    ...options,
    cache: "no-store",
    redirect: "error",
  });
  const body: unknown = response.status === 204 ? undefined : await response.json().catch(() => null);
  if (!response.ok) {
    const error = errorSchema.safeParse(body);
    throw new ScanRequestError(error.success ? error.data.detail.code : "service_unavailable");
  }
  const report = schema.safeParse(body);
  if (!report.success) throw new ScanRequestError("service_unavailable");
  return report.data;
}
