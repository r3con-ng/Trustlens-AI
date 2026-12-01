import { useState, useSyncExternalStore } from "react";
import { Moon, Sun } from "lucide-react";
import { savePreference } from "../app/preferences";

type Theme = "light" | "dark";

const darkMode = window.matchMedia("(prefers-color-scheme: dark)");

function subscribeToSystemTheme(update: () => void) {
  darkMode.addEventListener("change", update);
  return () => darkMode.removeEventListener("change", update);
}

function getSystemTheme(): Theme {
  return darkMode.matches ? "dark" : "light";
}

function getInitialOverride(): Theme | null {
  const theme = document.documentElement.dataset.theme;
  return theme === "light" || theme === "dark" ? theme : null;
}

export function ThemeToggle({ labels }: { labels: Record<Theme, string> }) {
  const [override, setOverride] = useState(getInitialOverride);
  const systemTheme = useSyncExternalStore(subscribeToSystemTheme, getSystemTheme);
  const currentTheme = override ?? systemTheme;
  const nextTheme = currentTheme === "dark" ? "light" : "dark";
  const Icon = currentTheme === "light" ? Sun : Moon;

  function toggleTheme() {
    document.documentElement.dataset.theme = nextTheme;
    setOverride(nextTheme);
    savePreference("theme", nextTheme);
  }

  return (
    <button
      type="button"
      className="theme-toggle"
      aria-label={labels[nextTheme]}
      title={labels[nextTheme]}
      onClick={toggleTheme}
    >
      <Icon size={18} aria-hidden="true" />
    </button>
  );
}
