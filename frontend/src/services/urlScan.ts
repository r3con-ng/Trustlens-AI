import { z } from "zod";
import { reportSchema, requestScan, urlTargetSchema } from "./analysis";

export const MAX_URL_LENGTH = 2048;

const urlReportSchema = reportSchema.extend({
  scan_type: z.literal("url"),
  target: urlTargetSchema,
});

export function checkUrl(url: string, signal: AbortSignal) {
  return requestScan("url", { url }, urlReportSchema, signal);
}
