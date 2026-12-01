import { z } from "zod";
import { ScannerPage } from "../components/ScannerPage";
import { TextScanReport } from "../components/TextScanReport";
import { emailScanCopy } from "../i18n/expandedScanCopy";
import type { Language } from "../i18n/landingCopy";
import { requestScan, textScanReportSchema } from "../services/analysis";

const maxLength = 48_000;
const emailReportSchema = textScanReportSchema.extend({
  scan_type: z.literal("email"),
  sender_domain: z.string().nullable(),
  attachment_count: z.number().int().nonnegative(),
});

async function readEmail(file: File) {
  if (!/\.eml$/i.test(file.name) || file.size > maxLength * 4) throw new Error("Unsupported email file");
  return new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer());
}

export function EmailScanPage({ language }: { language: Language }) {
  const copy = emailScanCopy[language];
  return (
    <ScannerPage
      title={copy.title}
      language={language}
      copy={copy}
      field={{ type: "text", maxLength, requiredError: "email_required", lengthError: "email_too_long" }}
      fileInput={{ label: copy.chooseFile, accept: ".eml,message/rfc822", error: copy.fileError, read: readEmail }}
      sideBySide
      check={(email, signal) => requestScan("email", { email }, emailReportSchema, signal)}
      renderReport={(report) => (
        <TextScanReport
          report={report}
          language={language}
          copy={copy}
          subject={report.sender_domain ? { label: copy.senderLabel, value: <code className="scan-host">{report.sender_domain}</code> } : undefined}
        />
      )}
    />
  );
}
