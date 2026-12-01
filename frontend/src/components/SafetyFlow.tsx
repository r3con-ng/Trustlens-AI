import { Link2, MessageSquare, Phone, ScanLine, ShieldCheck } from "lucide-react";
import { LazyMotion, useReducedMotion } from "motion/react";
import * as m from "motion/react-m";
import type { SafetyFlowCopy } from "../i18n/landingCopy";

const loadFlowAnimation = () => import("./flowAnimation").then((module) => module.domAnimation);

const inputs = [
  { key: "link", Icon: Link2 },
  { key: "message", Icon: MessageSquare },
  { key: "transcript", Icon: Phone },
] as const;

const inputPaths = [
  "M60 0v14c0 8 6 14 14 14h92c8 0 14 6 14 14v8",
  "M180 0v50",
  "M300 0v14c0 8-6 14-14 14h-92c-8 0-14 6-14 14v8",
];
const resultPaths = ["M180 0v31"];

function FlowConnector({ outgoing = false, animated }: { outgoing?: boolean; animated: boolean }) {
  const paths = outgoing ? resultPaths : inputPaths;

  return (
    <svg
      className={outgoing ? "flow-connector flow-connector--outgoing" : "flow-connector"}
      viewBox={`0 0 360 ${outgoing ? 36 : 50}`}
      preserveAspectRatio="none"
      aria-hidden="true"
    >
      {paths.map((path) => <path key={path} d={path} vectorEffect="non-scaling-stroke" />)}
      {animated && paths.map((path, index) => (
        <m.path
          key={`signal-${path}`}
          className="flow-connector__signal"
          d={path}
          initial={{ pathLength: 0, opacity: 0 }}
          animate={{ pathLength: [0, 1, 1], opacity: [0, 1, 0.65] }}
          transition={{ duration: 0.95, delay: outgoing ? 1.18 : 0.2 + index * 0.07, times: [0, 0.78, 1] }}
          vectorEffect="non-scaling-stroke"
        />
      ))}
      {outgoing && <path d="m175 27 5 5 5-5" vectorEffect="non-scaling-stroke" />}
    </svg>
  );
}

export function SafetyFlow({ copy }: { copy: SafetyFlowCopy }) {
  const animateFlow = !useReducedMotion();

  return (
    <figure className="safety-flow">
      <figcaption className="sr-only">{copy.caption}</figcaption>
      <LazyMotion features={loadFlowAnimation}>
        <div className="safety-flow__inner">
          <p className="safety-flow__label">{copy.inputs}</p>
          <ul className="flow-sources">
            {inputs.map(({ key, Icon }) => (
              <li className="flow-source" key={key}>
                <Icon size={18} strokeWidth={1.75} aria-hidden="true" />
                <span>{copy[key]}</span>
              </li>
            ))}
          </ul>
          <FlowConnector animated={animateFlow} />
          <m.div
            className="flow-step flow-step--engine"
            animate={animateFlow ? { scale: [1, 1.025, 1] } : undefined}
            transition={{ duration: 0.4, delay: 1.04 }}
          >
            <span className="flow-step__icon"><ScanLine size={21} aria-hidden="true" /></span>
            <div>
              <strong lang="en">TrustLens AI</strong>
              <p>{copy.engineDetail}</p>
            </div>
          </m.div>
          <FlowConnector outgoing animated={animateFlow} />
          <m.div
            className="flow-step flow-step--result"
            animate={animateFlow ? { scale: [1, 1.025, 1] } : undefined}
            transition={{ duration: 0.42, delay: 1.93 }}
          >
            <span className="flow-step__icon"><ShieldCheck size={21} aria-hidden="true" /></span>
            <div>
              <strong>{copy.result}</strong>
              <p>{copy.resultDetail}</p>
            </div>
          </m.div>
        </div>
      </LazyMotion>
    </figure>
  );
}
