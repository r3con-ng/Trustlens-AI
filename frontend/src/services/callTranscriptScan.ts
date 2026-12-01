import { z } from "zod";
import { requestScan, textScanReportSchema } from "./analysis";

export const MAX_TRANSCRIPT_LENGTH = 10_000;

const callTranscriptReportSchema = textScanReportSchema.extend({
  scan_type: z.literal("call_transcript"),
});

export function checkCallTranscript(transcript: string, signal: AbortSignal) {
  return requestScan("call-transcript", { transcript }, callTranscriptReportSchema, signal);
}
