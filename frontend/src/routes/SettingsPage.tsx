import { useState } from "react";
import { Link } from "react-router";
import { readPreference, savePreference } from "../app/preferences";
import { WorkspaceLoadState, WorkspacePage, useWorkspaceData } from "../components/WorkspacePage";
import type { Language } from "../i18n/landingCopy";
import { workspaceCopy } from "../i18n/workspaceCopy";
import { capabilities, createHistoryKey } from "../services/workspace";

export function SettingsPage({ language }: { language: Language }) {
  const copy = workspaceCopy[language];
  const { state, reload } = useWorkspaceData(capabilities);
  const [saveReports, setSaveReports] = useState(() => readPreference("saveReports") === "true");
  const [explain, setExplain] = useState(() => readPreference("explanations") === "true");
  const [storageError, setStorageError] = useState(false);

  function toggleHistory(enabled: boolean) {
    const saved = (!enabled || createHistoryKey()) && savePreference("saveReports", String(enabled));
    setStorageError(!saved);
    if (saved) setSaveReports(enabled);
  }

  function toggleExplanations(enabled: boolean) {
    const saved = savePreference("explanations", String(enabled));
    setStorageError(!saved);
    if (saved) setExplain(enabled);
  }

  return (
    <WorkspacePage language={language} title={copy.settings} intro={copy.settingsIntro}>
      {state.status !== "ready" && <WorkspaceLoadState language={language} status={state.status} reload={reload} />}
      <section className="scan-panel workspace-panel" aria-labelledby="privacy-history-title">
        <h2 id="privacy-history-title">{copy.history}</h2>
        <label className="workspace-toggle">
          <input type="checkbox" checked={saveReports} disabled={!saveReports && (state.status !== "ready" || !state.data.history)}
            onChange={(event) => toggleHistory(event.target.checked)} aria-describedby="history-privacy" />
          {copy.saveReports}
        </label>
        <p id="history-privacy">{copy.historyPrivacy}</p>
        {state.status === "ready" && !state.data.history && <p className="scan-help">{copy.notConfigured}</p>}
        <Link className="scan-back" to="/history">{copy.history}</Link>
      </section>
      <section className="scan-panel workspace-panel" aria-label="OpenRouter">
        <label className="workspace-toggle">
          <input type="checkbox" checked={explain} disabled={!explain && (state.status !== "ready" || !state.data.explanations)}
            onChange={(event) => toggleExplanations(event.target.checked)} aria-describedby="explanation-privacy" />
          {copy.explanations}
        </label>
        <p id="explanation-privacy">{copy.explanationPrivacy}</p>
        {state.status === "ready" && !state.data.explanations && <p className="scan-help">{copy.notConfigured}</p>}
      </section>
      {storageError && <p className="scan-error" role="alert">{copy.storageError}</p>}
    </WorkspacePage>
  );
}
