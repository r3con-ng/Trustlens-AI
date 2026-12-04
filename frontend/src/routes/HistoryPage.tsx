import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { readPreference } from "../app/preferences";
import { ScanReport } from "../components/ScanReport";
import { WorkspaceLoadState, WorkspacePage, useWorkspaceData } from "../components/WorkspacePage";
import type { Language } from "../i18n/landingCopy";
import { savedReportCopy, scanTitle, workspaceCopy } from "../i18n/workspaceCopy";
import { ScanRequestError, scanIdSchema } from "../services/analysis";
import { deleteScans, savedScan, savedScans, sendFeedback, type Feedback } from "../services/workspace";

function HistoryList({ language }: { language: Language }) {
  const copy = workspaceCopy[language];
  const { state, reload } = useWorkspaceData(savedScans);
  const [deleting, setDeleting] = useState(false);
  const [failed, setFailed] = useState(false);

  async function clearHistory() {
    if (deleting || !window.confirm(copy.deleteAllConfirm)) return;
    setDeleting(true);
    setFailed(false);
    try {
      await deleteScans();
      reload();
    } catch {
      setFailed(true);
    } finally {
      setDeleting(false);
    }
  }

  if (state.status !== "ready") return <WorkspaceLoadState language={language} status={state.status} reload={reload} />;
  if (state.data.length === 0) return <p role="status">{copy.historyEmpty}</p>;
  return (
    <>
      <ul className="scan-link-list">
        {state.data.map((item) => (
          <li key={item.scan_id} className="workspace-history-row">
            <div>
              <strong>{scanTitle(language, item.scan_type)}</strong> · {copy.assessment[item.assessment]}
              <p><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString(`${language}-IN`)}</time></p>
            </div>
            <Link className="scan-back" to={`/report/${item.scan_id}`}>{copy.openReport}</Link>
          </li>
        ))}
      </ul>
      <div className="workspace-actions">
        <button className="workspace-button" type="button" disabled={deleting} onClick={clearHistory}>{copy.deleteAll}</button>
        {failed && <p className="scan-error" role="alert">{copy.actionFailed}</p>}
      </div>
    </>
  );
}

export function HistoryPage({ language }: { language: Language }) {
  const copy = workspaceCopy[language];
  return (
    <WorkspacePage language={language} title={copy.history} intro={copy.historyIntro}>
      <section className="scan-panel workspace-panel" aria-label={copy.history}>
        {readPreference("historyKey") ? <HistoryList language={language} /> : <p>{copy.noHistoryKey}</p>}
        <Link className="scan-back" to="/settings">{copy.settings}</Link>
      </section>
    </WorkspacePage>
  );
}

function SavedReport({ id, language }: { id: string; language: Language }) {
  const copy = workspaceCopy[language];
  const load = useCallback((signal: AbortSignal) => savedScan(id, signal), [id]);
  const { state, reload } = useWorkspaceData(load);
  const navigate = useNavigate();
  const [action, setAction] = useState<"idle" | "pending" | "sent" | "failed">("idle");

  async function update(feedback?: Feedback) {
    if (action === "pending" || (feedback === undefined && !window.confirm(copy.deleteReportConfirm))) return;
    setAction("pending");
    try {
      if (feedback === undefined) {
        await deleteScans(id);
        navigate("/history", { replace: true });
      } else {
        await sendFeedback(id, feedback);
        setAction("sent");
      }
    } catch {
      setAction("failed");
    }
  }

  if (state.status !== "ready") {
    if (state.status === "error" && state.error instanceof ScanRequestError && state.error.code === "report_not_found") {
      return <p role="status">{copy.unavailable}</p>;
    }
    return <WorkspaceLoadState language={language} status={state.status} reload={reload} />;
  }
  return (
    <>
      <ScanReport report={state.data} language={language} copy={savedReportCopy(language)}
        subject={{ label: copy.openReport, value: scanTitle(language, state.data.scan_type) }} />
      <section className="scan-panel workspace-panel" aria-labelledby="feedback-title">
        <h2 id="feedback-title">{copy.feedbackTitle}</h2>
        <div className="workspace-actions">
          {(Object.keys(copy.feedback) as Feedback[]).map((item) => (
            <button key={item} className="workspace-button" type="button" disabled={action === "pending"}
              onClick={() => update(item)}>{copy.feedback[item]}</button>
          ))}
        </div>
        {action === "sent" && <p role="status">{copy.feedbackDone}</p>}
        {action === "failed" && <p className="scan-error" role="alert">{copy.actionFailed}</p>}
        <button className="workspace-button" type="button" disabled={action === "pending"} onClick={() => update()}>{copy.deleteReport}</button>
      </section>
    </>
  );
}

export function ReportPage({ language }: { language: Language }) {
  const { id } = useParams();
  const copy = workspaceCopy[language];
  const allowed = id !== undefined && scanIdSchema.safeParse(id).success && readPreference("historyKey");
  return (
    <WorkspacePage language={language} title={copy.openReport} back={{ path: "/history", label: copy.history }}>
      {allowed ? <SavedReport key={id} id={id} language={language} /> : <p role="status">{copy.unavailable}</p>}
    </WorkspacePage>
  );
}
