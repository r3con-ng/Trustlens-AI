import { z } from "zod";
import { readPreference, savePreference } from "../app/preferences";
import { assessmentSchema, reportSchema, requestApi, scanIdSchema, scanTypeSchema } from "./analysis";

const capabilitiesSchema = z.object({ history: z.boolean(), explanations: z.boolean() });
const intelligenceSchema = z.object({
  source: z.literal("urlhaus"),
  status: z.enum(["not_configured", "unavailable", "current"]),
  feed_updated_at: z.iso.datetime({ offset: true }).nullable(),
  listed_urls: z.number().int().nonnegative().nullable(),
});
const savedScansSchema = z.array(z.object({
  scan_id: scanIdSchema,
  scan_type: scanTypeSchema,
  created_at: z.iso.datetime({ offset: true }),
  assessment: assessmentSchema,
}));
const timeout = () => AbortSignal.timeout(8_000);

export function createHistoryKey() {
  if (readPreference("historyKey")) return true;
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  const key = Array.from(bytes, (byte) => byte.toString(16).padStart(2, "0")).join("");
  return savePreference("historyKey", key);
}

export function capabilities(signal: AbortSignal) {
  return requestApi("/capabilities", capabilitiesSchema, { signal });
}

export function intelligence(signal: AbortSignal) {
  return requestApi("/intelligence/summary", intelligenceSchema, { signal });
}

function historyHeaders() {
  return { Authorization: `Bearer ${readPreference("historyKey") ?? ""}` };
}

export function savedScans(signal: AbortSignal) {
  return requestApi("/scans", savedScansSchema, { headers: historyHeaders(), signal });
}

export function savedScan(id: string, signal: AbortSignal) {
  return requestApi(`/scans/${scanIdSchema.parse(id)}`, reportSchema, { headers: historyHeaders(), signal });
}

export function deleteScans(id?: string) {
  const path = id === undefined ? "/scans" : `/scans/${scanIdSchema.parse(id)}`;
  return requestApi(path, z.undefined(), { method: "DELETE", signal: timeout(), headers: historyHeaders() });
}

export type Feedback = "helpful" | "too_strong" | "missed_warning";

export function sendFeedback(id: string, verdict: Feedback) {
  return requestApi("/feedback", z.undefined(), {
    method: "POST",
    headers: { ...historyHeaders(), "Content-Type": "application/json" },
    body: JSON.stringify({ scan_id: scanIdSchema.parse(id), verdict }),
    signal: timeout(),
  });
}
