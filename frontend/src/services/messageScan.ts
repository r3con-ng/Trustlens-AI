import { z } from "zod";
import { requestScan, textScanReportSchema } from "./analysis";

export const MAX_MESSAGE_LENGTH = 5000;

const messageReportSchema = textScanReportSchema.extend({
  scan_type: z.literal("message"),
});

export function checkMessage(text: string, signal: AbortSignal) {
  return requestScan("message", { text }, messageReportSchema, signal);
}
