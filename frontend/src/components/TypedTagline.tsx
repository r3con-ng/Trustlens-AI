import { useEffect, useMemo, useState } from "react";
import { useReducedMotion } from "motion/react";
import type { Language } from "../i18n/landingCopy";

export function TypedTagline({ headline, language }: {
  headline: readonly [string, string];
  language: Language;
}) {
  const reduceMotion = useReducedMotion();
  const [typed, setTyped] = useState(0);
  const lines = useMemo(() => {
    const segmenter = new Intl.Segmenter(language, { granularity: "grapheme" });
    return headline.map((line) => Array.from(segmenter.segment(line), ({ segment }) => segment));
  }, [headline, language]);
  const firstLineLength = lines[0].length;
  const length = firstLineLength + lines[1].length;

  useEffect(() => {
    if (reduceMotion || typed >= length) return;

    const delay = typed === 0 || typed === firstLineLength ? 170 : 48;
    const timer = window.setTimeout(() => setTyped(typed + 1), delay);
    return () => window.clearTimeout(timer);
  }, [firstLineLength, length, reduceMotion, typed]);

  const visibleCount = reduceMotion ? length : typed;

  return (
    <h1 id="hero-title">
      <span className="sr-only">{headline.join(" ")}</span>
      <span aria-hidden="true">
        {lines.map((line, index) => {
          const start = index === 0 ? 0 : firstLineLength;
          const visible = line.slice(0, Math.max(0, visibleCount - start)).join("");
          const typingHere = visibleCount >= start && visibleCount < start + line.length;

          return (
            <span className="tagline__line" key={index}>
              <span className="tagline__reserve">{headline[index]}</span>
              <span className="tagline__typed">
                {visible}
                {typingHere && <span className="tagline__cursor" />}
              </span>
            </span>
          );
        })}
      </span>
    </h1>
  );
}
