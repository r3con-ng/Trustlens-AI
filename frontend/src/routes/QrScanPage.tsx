import { z } from "zod";
import { ScanHost, ScanReport } from "../components/ScanReport";
import { ScannerPage } from "../components/ScannerPage";
import { qrScanCopy } from "../i18n/expandedScanCopy";
import type { Language } from "../i18n/landingCopy";
import { reportSchema, requestScan, urlTargetSchema } from "../services/analysis";

const qrReportSchema = z.discriminatedUnion("payload_type", [
  reportSchema.extend({ scan_type: z.literal("qr"), payload_type: z.literal("url"), target: urlTargetSchema }),
  reportSchema.extend({
    scan_type: z.literal("qr"), payload_type: z.enum(["payment", "other", "invalid_url"]), target: z.null(),
  }),
]);

async function readQrImage(file: File) {
  const types = ["image/png", "image/jpeg", "image/webp"];
  if (file.size > 8_000_000 || !types.includes(file.type)) throw new Error("Unsupported image");

  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > 16_000_000) throw new Error("Image too large");
    const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext("2d", { willReadFrequently: true });
    if (!context) throw new Error("Image decoder is unavailable");
    context.fillStyle = "white";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    const { default: decode } = await import("jsqr");
    const result = decode(context.getImageData(0, 0, canvas.width, canvas.height).data, canvas.width, canvas.height);
    if (!result?.data.trim()) throw new Error("No supported QR payload found");
    return result.data;
  } finally {
    bitmap.close();
  }
}

export function QrScanPage({ language }: { language: Language }) {
  const copy = qrScanCopy[language];
  return (
    <ScannerPage
      title={copy.title}
      language={language}
      copy={copy}
      field={{ type: "text", maxLength: 4096, requiredError: "qr_required", lengthError: "qr_too_long" }}
      fileInput={{ label: copy.chooseFile, accept: "image/png,image/jpeg,image/webp", error: copy.fileError, read: readQrImage }}
      check={(payload, signal) => requestScan("qr", { payload }, qrReportSchema, signal)}
      renderReport={(report) => (
        <ScanReport
          report={report}
          language={language}
          copy={copy}
          subject={report.payload_type === "url"
            ? { label: copy.host, value: <ScanHost {...report.target} /> }
            : { label: copy.kind, value: copy.kinds[report.payload_type] }}
        />
      )}
    />
  );
}
