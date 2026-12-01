import { useLayoutEffect } from "react";
import { ArrowDown, ArrowRight, Link2, Mail, MessageSquare, Phone, QrCode } from "lucide-react";
import { Link } from "react-router";
import { SafetyFlow } from "../components/SafetyFlow";
import { TypedTagline } from "../components/TypedTagline";
import { landingCopy, type Language } from "../i18n/landingCopy";

const scanners = [
  { key: "url", id: "url-check", number: "01", Icon: Link2, path: "/scan/url" },
  { key: "message", id: "message-check", number: "02", Icon: MessageSquare, path: "/scan/message" },
  { key: "call", id: "call-transcript", number: "03", Icon: Phone, path: "/scan/call" },
  { key: "email", id: "email-check", number: "04", Icon: Mail, path: "/scan/email" },
  { key: "qr", id: "qr-check", number: "05", Icon: QrCode, path: "/scan/qr" },
] as const;

export function LandingPage({ language }: { language: Language }) {
  const copy = landingCopy[language];

  useLayoutEffect(() => {
    document.title = `TrustLens AI — ${copy.headline.join(" ")}`;
  }, [copy.headline]);

  return (
    <main id="main-content" tabIndex={-1}>
      <section className="container hero" aria-labelledby="hero-title">
        <div className="hero__copy">
          <p className="eyebrow hero__eyebrow">{copy.eyebrow}</p>
          <TypedTagline key={language} headline={copy.headline} language={language} />
          <p className="hero__intro">{copy.intro}</p>
          <a href="#scanners" className="primary-link">
            {copy.explore}
            <ArrowDown size={17} aria-hidden="true" />
          </a>
        </div>
        <SafetyFlow copy={copy.flow} />
      </section>

      <section className="container section" id="scanners" aria-labelledby="scanners-title" tabIndex={-1}>
        <p className="eyebrow">{copy.scanners}</p>
        <h2 id="scanners-title">{copy.scannerHeading}</h2>
        <p className="preview-note">{copy.previewNote}</p>
        <div className="scanner-list">
          {scanners.map(({ key, id, number, Icon, path }) => {
            const brief = copy.briefs[key];
            return (
              <section className="scanner-brief" id={id} key={id} aria-labelledby={`${id}-title`}>
                <div className="scanner-brief__top">
                  <span className="scanner-brief__icon"><Icon size={22} strokeWidth={1.65} aria-hidden="true" /></span>
                  <span className="scanner-brief__number" aria-hidden="true">{number}</span>
                </div>
                <h3 id={`${id}-title`}>{brief.title}</h3>
                <p className="scanner-brief__description">{brief.description}</p>
                <div className="scanner-brief__scope">
                  <span>{brief.scope}</span>
                  <Link className="scanner-brief__link" to={path}>
                    {copy.openScanner[key]}
                    <ArrowRight size={16} aria-hidden="true" />
                  </Link>
                </div>
              </section>
            );
          })}
        </div>
      </section>

      <section className="container section method-section" id="how-it-works" aria-labelledby="method-title" tabIndex={-1}>
        <div>
          <p className="eyebrow">{copy.methodology}</p>
          <h2 id="method-title">{copy.methodHeading}</h2>
          <p className="method-section__intro">{copy.methodIntro}</p>
        </div>
        <dl className="method-notes">
          {copy.methodNotes.map(({ title, description }) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{description}</dd>
            </div>
          ))}
        </dl>
      </section>
    </main>
  );
}
