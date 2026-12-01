import { useEffect, useLayoutEffect, useState, type ReactNode } from "react";
import { ArrowLeft } from "lucide-react";
import { Link } from "react-router";
import type { Language } from "../i18n/landingCopy";
import { workspaceCopy } from "../i18n/workspaceCopy";
import "../styles/workspace.css";

export function WorkspacePage({ language, title, intro, back, children }: {
  language: Language;
  title: string;
  intro?: string;
  back?: { path: string; label: string };
  children: ReactNode;
}) {
  useLayoutEffect(() => { document.title = `TrustLens AI — ${title}`; }, [title]);
  return (
    <main className="container scan-layout" id="main-content" tabIndex={-1}>
      <div className="scan-intro">
        <Link className="scan-back" to={back?.path ?? "/dashboard"}>
          <ArrowLeft size={16} aria-hidden="true" />{back?.label ?? workspaceCopy[language].dashboard}
        </Link>
        <h1>{title}</h1>
        {intro && <p>{intro}</p>}
      </div>
      {children}
    </main>
  );
}

type Resource<T> = { status: "pending" } | { status: "error"; error: unknown } | { status: "ready"; data: T };

export function useWorkspaceData<T>(load: (signal: AbortSignal) => Promise<T>) {
  const [state, setState] = useState<Resource<T>>({ status: "pending" });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(8_000)]);
    load(signal).then(
      (data) => { if (!controller.signal.aborted) setState({ status: "ready", data }); },
      (error: unknown) => { if (!controller.signal.aborted) setState({ status: "error", error }); },
    );
    return () => controller.abort();
  }, [load, attempt]);

  function reload() {
    setState({ status: "pending" });
    setAttempt((value) => value + 1);
  }

  return { state, reload };
}

export function WorkspaceLoadState({ language, status, reload }: {
  language: Language;
  status: "pending" | "error";
  reload: () => void;
}) {
  const copy = workspaceCopy[language];
  if (status === "pending") return <p role="status">{copy.loading}</p>;
  return (
    <div className="workspace-actions">
      <p role="alert">{copy.loadFailed}</p>
      <button type="button" className="workspace-button" onClick={reload}>{copy.retry}</button>
    </div>
  );
}
