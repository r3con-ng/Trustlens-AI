import { ScanHost, ScanReport } from "../components/ScanReport";
import { ScannerPage } from "../components/ScannerPage";
import { landingCopy, type Language } from "../i18n/landingCopy";
import { urlScanCopy } from "../i18n/urlScanCopy";
import { checkUrl, MAX_URL_LENGTH } from "../services/urlScan";

export function UrlScanPage({ language }: { language: Language }) {
  const copy = urlScanCopy[language];

  return (
    <ScannerPage
      title={landingCopy[language].briefs.url.title}
      language={language}
      copy={copy}
      field={{ type: "url", maxLength: MAX_URL_LENGTH, requiredError: "url_required", lengthError: "url_too_long" }}
      check={checkUrl}
      renderReport={(report) => (
        <ScanReport
          report={report}
          language={language}
          copy={copy}
          subject={{ label: copy.host, value: <ScanHost {...report.target} /> }}
        />
      )}
    />
  );
}
