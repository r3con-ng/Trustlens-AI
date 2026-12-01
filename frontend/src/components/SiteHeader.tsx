import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { Languages, Menu, X } from "lucide-react";
import { Link } from "react-router";
import { ThemeToggle } from "./ThemeToggle";
import { landingCopy, type Language } from "../i18n/landingCopy";

const brandLogo = document.querySelector<HTMLMetaElement>('meta[name="trustlens-logo"]')?.content
  ?? "/trustlens.svg";

export function SiteHeader({ language, onSwitchLanguage }: {
  language: Language;
  onSwitchLanguage: () => void;
}) {
  const labels = landingCopy[language];
  const [menuOpen, setMenuOpen] = useState(false);
  const header = useRef<HTMLElement>(null);
  const menuButton = useRef<HTMLButtonElement>(null);
  const firstLink = useRef<HTMLAnchorElement>(null);

  useLayoutEffect(() => {
    if (menuOpen) firstLink.current?.focus({ preventScroll: true });
  }, [menuOpen]);

  useEffect(() => {
    if (!menuOpen) return;

    function dismissOutside(event: PointerEvent) {
      if (event.target instanceof Node && !header.current?.contains(event.target)) {
        setMenuOpen(false);
      }
    }

    const desktop = window.matchMedia("(min-width: 42rem)");
    function dismissOnDesktop(event: MediaQueryListEvent) {
      if (event.matches) setMenuOpen(false);
    }

    document.addEventListener("pointerdown", dismissOutside);
    desktop.addEventListener("change", dismissOnDesktop);
    return () => {
      document.removeEventListener("pointerdown", dismissOutside);
      desktop.removeEventListener("change", dismissOnDesktop);
    };
  }, [menuOpen]);

  const languageCode = language.toUpperCase();
  const MenuIcon = menuOpen ? X : Menu;

  return (
    <header
      className="site-header"
      ref={header}
      onBlur={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget)) setMenuOpen(false);
      }}
      onKeyDown={(event) => {
        if (menuOpen && event.key === "Escape") {
          event.preventDefault();
          setMenuOpen(false);
          menuButton.current?.focus();
        }
      }}
    >
      <div className="site-header__inner">
        <Link to="/#top" className="brand" onClick={() => setMenuOpen(false)}>
          <img src={brandLogo} width="36" height="36" alt="" />
          <span lang="en">TrustLens AI</span>
        </Link>
        <nav id="primary-navigation" className="site-nav" aria-label={labels.navigation} data-open={menuOpen}>
          <Link ref={firstLink} to="/#scanners" onClick={() => setMenuOpen(false)}>{labels.scanners}</Link>
          <Link to="/#how-it-works" onClick={() => setMenuOpen(false)}>{labels.methodology}</Link>
        </nav>
        <div className="site-controls">
          <button
            type="button"
            className="language-toggle"
            aria-label={`${languageCode} — ${labels.changeLanguage}`}
            title={labels.changeLanguage}
            onClick={onSwitchLanguage}
          >
            <Languages size={16} aria-hidden="true" />
            <span>{languageCode}</span>
          </button>
          <ThemeToggle labels={labels.theme} />
          <button
            type="button"
            className="menu-toggle"
            ref={menuButton}
            aria-label={menuOpen ? labels.closeMenu : labels.openMenu}
            aria-expanded={menuOpen}
            aria-controls="primary-navigation"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <MenuIcon size={19} aria-hidden="true" />
          </button>
        </div>
      </div>
    </header>
  );
}
