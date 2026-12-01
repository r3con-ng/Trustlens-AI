import { ScannerPage } from "../components/ScannerPage";
import { TextScanReport } from "../components/TextScanReport";
import { callTranscriptCopy } from "../i18n/callTranscriptCopy";
import { landingCopy, type Language } from "../i18n/landingCopy";
import { checkCallTranscript, MAX_TRANSCRIPT_LENGTH } from "../services/callTranscriptScan";

export function CallTranscriptPage({ language }: { language: Language }) {
  const copy = callTranscriptCopy[language];

  return (
    <ScannerPage
      title={landingCopy[language].briefs.call.title}
      language={language}
      copy={copy}
      field={{
        type: "text",
        maxLength: MAX_TRANSCRIPT_LENGTH,
        requiredError: "transcript_required",
        lengthError: "transcript_too_long",
      }}
      sideBySide
      check={checkCallTranscript}
      renderReport={(report) => <TextScanReport report={report} language={language} copy={copy} />}
    />
  );
}
