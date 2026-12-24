import { useLayoutEffect, useRef, useState } from "react";
import { ArrowUp } from "lucide-react";
import { Link, Navigate, Route, Routes, useLocation } from "react-router";
import { SiteHeader } from "../components/SiteHeader";
import { landingCopy, type Language } from "../i18n/landingCopy";
import { workspaceCopy } from "../i18n/workspaceCopy";
import { CallTranscriptPage } from "../routes/CallTranscriptPage";
import { AudioUploadPage } from "../routes/AudioUploadPage";
import { AboutPage, DashboardPage } from "../routes/DashboardPage";
import { EmailScanPage } from "../routes/EmailScanPage";
import { HistoryPage, ReportPage } from "../routes/HistoryPage";
import { LandingPage } from "../routes/LandingPage";
import { MessageScanPage } from "../routes/MessageScanPage";
import { QrScanPage } from "../routes/QrScanPage";
import { SettingsPage } from "../routes/SettingsPage";
import { UrlScanPage } from "../routes/UrlScanPage";
import { readPreference, savePreference } from "./preferences";

export function App() {
  const [language, setLanguage] = useState<Language>(() =>
    readPreference("language") === "hi" ? "hi" : "en",
  );
  const copy = landingCopy[language];
  const { hash, key } = useLocation();
  const previousLocation = useRef(key);

  useLayoutEffect(() => {
    document.documentElement.lang = language;
  }, [language]);

  useLayoutEffect(() => {
    const navigated = previousLocation.current !== key;
    previousLocation.current = key;
    const destination = document.getElementById(hash.slice(1));
    if (destination && destination !== document.body) {
      destination.scrollIntoView();
      destination.focus({ preventScroll: true });
    } else if (navigated) {
      window.scrollTo(0, 0);
      document.getElementById("main-content")?.focus({ preventScroll: true });
    }
  }, [hash, key]);

  function switchLanguage() {
    const nextLanguage = language === "en" ? "hi" : "en";
    setLanguage(nextLanguage);
    savePreference("language", nextLanguage);
  }

  return (
    <>
      <a className="skip-link" href="#main-content">{copy.skip}</a>
      <SiteHeader language={language} onSwitchLanguage={switchLanguage} />
      <Routes>
        <Route path="/" element={<LandingPage language={language} />} />
        <Route path="/scan/url" element={<UrlScanPage language={language} />} />
        <Route path="/scan/message" element={<MessageScanPage language={language} />} />
        <Route path="/scan/call" element={<CallTranscriptPage language={language} />} />
        <Route path="/scan/audio" element={<AudioUploadPage language={language} />} />
        <Route path="/scan/email" element={<EmailScanPage language={language} />} />
        <Route path="/scan/qr" element={<QrScanPage language={language} />} />
        <Route path="/dashboard" element={<DashboardPage language={language} />} />
        <Route path="/history" element={<HistoryPage language={language} />} />
        <Route path="/report/:id" element={<ReportPage language={language} />} />
        <Route path="/settings" element={<SettingsPage language={language} />} />
        <Route path="/about" element={<AboutPage language={language} />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <footer className="site-footer">
        <div className="container site-footer__inner">
          <p>{copy.footerNote} <Link className="footer-dashboard" to="/dashboard">{workspaceCopy[language].dashboard}</Link></p>
          <a href="#top" className="back-to-top">
            {copy.backToTop}
            <ArrowUp size={16} aria-hidden="true" />
          </a>
        </div>
      </footer>
    </>
  );
}
