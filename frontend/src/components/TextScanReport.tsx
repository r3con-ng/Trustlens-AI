import type { ComponentProps } from "react";
import type { Language } from "../i18n/landingCopy";
import type { TextScanReportCopy } from "../i18n/scanCopy";
import type { TextScanReportData } from "../services/analysis";
import { ScanEvidence, ScanHost, ScanReport } from "./ScanReport";

export function TextScanReport({ report, language, copy, subject }: {
  report: TextScanReportData;
  language: Language;
  copy: TextScanReportCopy;
  subject?: ComponentProps<typeof ScanReport>["subject"];
}) {
  return (
    <ScanReport
      report={report}
      language={language}
      copy={copy}
      subject={subject ?? { label: copy.languageLabel, value: copy.languages[report.language.primary] }}
    >
      {report.embedded_urls.length > 0 && (
        <section className="scan-report__group" aria-labelledby="embedded-links-title">
          <h3 id="embedded-links-title">{copy.links}</h3>
          <ul className="scan-link-list">
            {report.embedded_urls.map((link, index) => (
              <li key={index}>
                <div className="scan-evidence__heading">
                  <ScanHost {...link.target} />
                  <span className="scan-status" data-assessment={link.assessment}>
                    {copy.linkAssessment[link.assessment]}
                  </span>
                </div>
                <ScanEvidence indicators={link.indicators} language={language} empty={copy.noLinkEvidence} />
              </li>
            ))}
          </ul>
        </section>
      )}
    </ScanReport>
  );
}
