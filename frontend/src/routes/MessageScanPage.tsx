import { ScannerPage } from "../components/ScannerPage";
import { TextScanReport } from "../components/TextScanReport";
import { landingCopy, type Language } from "../i18n/landingCopy";
import { messageScanCopy } from "../i18n/messageScanCopy";
import { checkMessage, MAX_MESSAGE_LENGTH } from "../services/messageScan";

export function MessageScanPage({ language }: { language: Language }) {
  const copy = messageScanCopy[language];

  return (
    <ScannerPage
      title={landingCopy[language].briefs.message.title}
      language={language}
      copy={copy}
      field={{ type: "text", maxLength: MAX_MESSAGE_LENGTH, requiredError: "message_required", lengthError: "message_too_long" }}
      sideBySide
      check={checkMessage}
      renderReport={(report) => <TextScanReport report={report} language={language} copy={copy} />}
    />
  );
}
