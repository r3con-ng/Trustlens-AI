import { useEffect, useRef, type ReactNode } from "react";
import { Link } from "react-router";
import type { Language } from "../i18n/landingCopy";
import { sharedScanCopy, type ScanReportCopy } from "../i18n/scanCopy";
import { workspaceCopy } from "../i18n/workspaceCopy";
import type { ScanReportData, UrlTarget } from "../services/analysis";

export function ScanHost({ hostname, port }: UrlTarget) {
  const host = port === null ? hostname : `${hostname.includes(":") ? `[${hostname}]` : hostname}:${port}`;
  return <code className="scan-host" dir="ltr">{host}</code>;
}

export function ScanEvidence({ indicators, language, empty }: {
  indicators: ScanReportData["indicators"];
  language: Language;
  empty: string;
}) {
  if (indicators.length === 0) return <p>{empty}</p>;
  const { severity } = sharedScanCopy[language];
  const { sourceLabels } = workspaceCopy[language];

  return (
    <ul className="scan-evidence">
      {indicators.map((indicator) => (
        <li key={indicator.id}>
          <div className="scan-evidence__heading">
            <strong>{indicator.title[language]}</strong>
            <span className="scan-status" data-severity={indicator.severity}>{severity[indicator.severity]}</span>
          </div>
          {indicator.source !== "rule_engine" && <p className="scan-help">{sourceLabels[indicator.source]}</p>}
          <p>{indicator.evidence[language]}</p>
        </li>
      ))}
    </ul>
  );
}

export function ScanReport({ report, language, copy, subject, children }: {
  report: ScanReportData;
  language: Language;
  copy: ScanReportCopy;
  subject: { label: string; value: ReactNode };
  children?: ReactNode;
}) {
  const labels = sharedScanCopy[language];
  const workspace = workspaceCopy[language];
  const heading = useRef<HTMLHeadingElement>(null);
  const scanTime = new Intl.DateTimeFormat(`${language}-IN`, { dateStyle: "medium", timeStyle: "short" })
    .format(new Date(report.created_at));

  useEffect(() => {
    heading.current?.focus();
  }, [report]);

  return (
    <section className="scan-panel scan-report" aria-labelledby="report-title">
      <div>
        <h2 id="report-title" ref={heading} tabIndex={-1}>{labels.result}</h2>
        <p className="scan-report__assessment" data-assessment={report.assessment}>
          {copy.assessment[report.assessment]}
        </p>
        <p className="scan-report__summary">{report.summary[language]}</p>
        <dl className="scan-report__meta">
          <div>
            <dt>{subject.label}</dt>
            <dd>{subject.value}</dd>
          </div>
          <div>
            <dt>{labels.riskScore}</dt>
            <dd>{report.risk_score === null ? labels.unscored : `${report.risk_score}/100`}</dd>
          </div>
          <div>
            <dt>{labels.checkedAt}</dt>
            <dd><time dateTime={report.created_at}>{scanTime}</time></dd>
          </div>
        </dl>
      </div>

      <section className="scan-report__group" aria-labelledby="evidence-title">
        <h3 id="evidence-title">{copy.evidence}</h3>
        <ScanEvidence indicators={report.indicators} language={language} empty={copy.noEvidence} />
      </section>

      {children}

      <section className="scan-report__group" aria-labelledby="checks-title">
        <h3 id="checks-title">{copy.checks}</h3>
        <dl className="scan-checks">
          {report.checks.map((check) => (
            <div key={check.name}>
              <dt>
                <strong>{check.title[language]}</strong>
                <span className="scan-status" data-status={check.status}>
                  {check.name === "evidence_explanation" && check.status === "not_applicable"
                    ? labels.notApplicable : labels.status[check.status]}
                </span>
              </dt>
              <dd>{check.detail[language]}</dd>
            </div>
          ))}
        </dl>
      </section>

      <section className="scan-report__group" aria-labelledby="recommendations-title">
        <h3 id="recommendations-title">{labels.recommendations}</h3>
        <ul className="scan-notes">
          {report.recommendations.map((note) => <li key={note.en}>{note[language]}</li>)}
        </ul>
      </section>

      <section className="scan-report__group" aria-labelledby="limitations-title">
        <h3 id="limitations-title">{copy.limitations}</h3>
        <ul className="scan-notes">
          {report.limitations.map((note) => <li key={note.en}>{note[language]}</li>)}
        </ul>
      </section>
      {report.history_status === "saved" && (
        <div className="scan-report__group">
          <p role="status">{workspace.saved}</p>
          <Link className="scan-back" to={`/report/${report.scan_id}`}>{workspace.openReport}</Link>
        </div>
      )}
      {report.history_status === "unavailable" && <p className="scan-error" role="status">{workspace.saveFailed}</p>}
    </section>
  );
}
