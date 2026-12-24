import { z } from "zod";
import { requestApi, ScanRequestError, textScanReportSchema } from "./analysis";

export const MAX_AUDIO_BYTES = 4 * 1024 * 1024;
export const AUDIO_EXTENSIONS = [
  ".wav", ".mp3", ".ogg", ".oga", ".opus", ".flac", ".m4a", ".mp4", ".webm",
] as const;

const localizedText = z.object({ en: z.string(), hi: z.string() });
const callTranscriptReportSchema = textScanReportSchema.extend({
  scan_type: z.literal("call_transcript"),
});

export const audioIntakeReportSchema = z.object({
  schema_version: z.literal("1.0"),
  scan_id: z.string().regex(/^[0-9a-f]{32}$/),
  scan_type: z.literal("audio"),
  created_at: z.iso.datetime({ offset: true }),
  validation: z.object({
    format: z.enum(["wav", "mp3", "ogg", "flac", "m4a", "webm"]),
    size_bytes: z.number().int().min(0).max(MAX_AUDIO_BYTES),
    consent: z.literal(true),
  }),
  transcription: z.object({
    status: z.literal("not_available"),
    detail: localizedText,
  }),
  checks: z.array(z.object({
    name: z.string(),
    title: localizedText,
    status: z.enum(["completed", "partial", "not_applicable", "not_configured", "not_available"]),
    detail: localizedText,
  })),
  limitations: z.array(localizedText),
  recommendations: z.array(localizedText),
  transcript_analysis: callTranscriptReportSchema.nullable(),
});

export type AudioIntakeReport = z.infer<typeof audioIntakeReportSchema>;

export async function checkAudioIntake(file: File, consent: boolean, signal: AbortSignal): Promise<AudioIntakeReport> {
  if (!consent) throw new ScanRequestError("consent_required");
  if (file.size === 0) throw new ScanRequestError("audio_empty");
  if (file.size > MAX_AUDIO_BYTES) throw new ScanRequestError("audio_too_large");
  const extension = AUDIO_EXTENSIONS.find((item) => file.name.toLowerCase().endsWith(item));
  if (!extension) throw new ScanRequestError("audio_unsupported");

  const body = new FormData();
  body.append("consent", "true");
  // Replace the original filename so private recording names never leave the device.
  body.append("audio", file, `recording${extension}`);
  return requestApi("/audio/intake", audioIntakeReportSchema, { method: "POST", body, signal });
}
