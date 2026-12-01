import { ArrowRight, History, Info, Link2, Mail, MessageSquare, Phone, QrCode, SlidersHorizontal } from "lucide-react";
import { Link } from "react-router";
import { WorkspaceLoadState, WorkspacePage, useWorkspaceData } from "../components/WorkspacePage";
import { landingCopy, type Language } from "../i18n/landingCopy";
import { scanTitle, workspaceCopy } from "../i18n/workspaceCopy";
import { intelligence } from "../services/workspace";

const scanners = [
  { type: "url", path: "url", Icon: Link2 },
  { type: "message", path: "message", Icon: MessageSquare },
  { type: "call_transcript", path: "call", Icon: Phone },
  { type: "email", path: "email", Icon: Mail },
  { type: "qr", path: "qr", Icon: QrCode },
] as const;

export function DashboardPage({ language }: { language: Language }) {
  const copy = workspaceCopy[language];
  const { state, reload } = useWorkspaceData(intelligence);
  const pages = [
    { path: "/history", label: copy.history, Icon: History },
    { path: "/settings", label: copy.settings, Icon: SlidersHorizontal },
    { path: "/about", label: copy.about, Icon: Info },
  ];

  return (
    <WorkspacePage language={language} title={copy.dashboard} intro={copy.dashboardIntro}
      back={{ path: "/#scanners", label: landingCopy[language].scanners }}>
      <section className="scan-panel workspace-panel" aria-labelledby="tools-title">
        <h2 id="tools-title">{landingCopy[language].scanners}</h2>
        <ul className="workspace-links">
          {scanners.map(({ type, path, Icon }) => (
            <li key={type}>
              <Link to={`/scan/${path}`}>
                <Icon size={19} aria-hidden="true" />{scanTitle(language, type)}<ArrowRight size={15} aria-hidden="true" />
              </Link>
            </li>
          ))}
        </ul>
      </section>
      <section className="scan-panel workspace-panel" aria-labelledby="intel-title">
        <h2 id="intel-title">{copy.sourceTitle}</h2>
        {state.status === "ready" ? (
          <>
            <p className="scan-status" data-status={state.data.status === "current" ? "completed" : "not_available"}>
              {copy.sourceStatus[state.data.status]}
            </p>
            {state.data.feed_updated_at && <p>{copy.sourceUpdated}: <time dateTime={state.data.feed_updated_at}>
              {new Date(state.data.feed_updated_at).toLocaleString(`${language}-IN`, { timeZone: "UTC" })} UTC
            </time></p>}
            {state.data.listed_urls !== null && <p>{copy.sourceEntries}: {state.data.listed_urls.toLocaleString(`${language}-IN`)}</p>}
          </>
        ) : <WorkspaceLoadState language={language} status={state.status} reload={reload} />}
      </section>
      <nav aria-label={copy.dashboard}>
        <ul className="workspace-links">
          {pages.map(({ path, label, Icon }) => (
            <li key={path}><Link to={path}><Icon size={19} aria-hidden="true" />{label}<ArrowRight size={15} aria-hidden="true" /></Link></li>
          ))}
        </ul>
      </nav>
    </WorkspacePage>
  );
}

export function AboutPage({ language }: { language: Language }) {
  const copy = workspaceCopy[language];
  return (
    <WorkspacePage language={language} title={copy.about} intro={copy.methodIntro}>
      {copy.method.map(({ title, body }) => (
        <section className="scan-panel workspace-panel" key={title}>
          <h2>{title}</h2><p>{body}</p>
        </section>
      ))}
    </WorkspacePage>
  );
}
