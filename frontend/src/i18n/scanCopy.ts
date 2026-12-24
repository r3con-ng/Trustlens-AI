import type { ScanErrorCode, ScanReportData, TextScanReportData } from "../services/analysis";
import type { Language } from "./landingCopy";

export type ScanFormCopy = {
  intro: string;
  formHeading: string;
  label: string;
  placeholder: string;
  help: string;
  privacy: string;
  audioLink?: string;
  submit: string;
  loading: string;
  waiting: string;
  errors: Record<"invalid_request" | "service_unavailable", string> & Partial<Record<ScanErrorCode, string>>;
};

export type ScanReportCopy = {
  assessment: Record<ScanReportData["assessment"], string>;
  evidence: string;
  noEvidence: string;
  checks: string;
  limitations: string;
};

type SharedTextReportCopy = Pick<ScanReportCopy, "checks" | "limitations"> & {
  languageLabel: string;
  languages: Record<TextScanReportData["language"]["primary"], string>;
  linkAssessment: ScanReportCopy["assessment"];
  noLinkEvidence: string;
};

export type TextScanReportCopy = Pick<ScanReportCopy, "assessment" | "evidence" | "noEvidence"> &
  SharedTextReportCopy & { links: string };

export const sharedTextReportCopy = {
  en: {
    languageLabel: "Estimated language",
    languages: { en: "English", hi: "Hindi", hinglish: "Hinglish / Roman Hindi", mixed: "Mixed scripts", unknown: "Undetermined" },
    linkAssessment: { suspicious: "Suspicious address", inconclusive: "Inconclusive" },
    noLinkEvidence: "No common warning signs were found in this address.",
    checks: "Checks and availability",
    limitations: "What this check can’t tell you",
  },
  hi: {
    languageLabel: "भाषा का अनुमान",
    languages: { en: "अंग्रेज़ी", hi: "हिंदी", hinglish: "हिंग्लिश / रोमन हिंदी", mixed: "मिली-जुली लिपियाँ", unknown: "पता नहीं चला" },
    linkAssessment: { suspicious: "संदिग्ध पता", inconclusive: "पक्का नतीजा नहीं" },
    noLinkEvidence: "इस पते में कोई आम चेतावनी संकेत नहीं मिला।",
    checks: "जाँच और उनकी उपलब्धता",
    limitations: "इस जाँच से क्या पता नहीं चलता",
  },
} satisfies Record<Language, SharedTextReportCopy>;

type SharedScanCopy = {
  back: string;
  result: string;
  riskScore: string;
  unscored: string;
  checkedAt: string;
  severity: Record<ScanReportData["indicators"][number]["severity"], string>;
  status: Record<ScanReportData["checks"][number]["status"], string>;
  recommendations: string;
  readingFile: string;
  rateLimited: string;
  notApplicable: string;
};

export const sharedScanCopy = {
  en: {
    back: "Back to scanners",
    result: "Safety result",
    riskScore: "Risk score",
    unscored: "Not available",
    checkedAt: "Checked at",
    severity: { low: "Contextual", medium: "Needs review" },
    status: {
      completed: "Completed",
      partial: "Partially checked",
      not_applicable: "No links found",
      not_configured: "Not configured",
      not_available: "Not available",
    },
    recommendations: "What to verify",
    readingFile: "Reading the file on this device…",
    rateLimited: "Too many requests. Wait a minute and try again.",
    notApplicable: "Not applicable",
  },
  hi: {
    back: "जाँच के टूल पर लौटें",
    result: "जाँच का नतीजा",
    riskScore: "जोखिम स्कोर",
    unscored: "उपलब्ध नहीं",
    checkedAt: "जाँच का समय",
    severity: { low: "संदर्भ पर निर्भर", medium: "दोबारा जाँचें" },
    status: {
      completed: "पूरी हुई",
      partial: "आंशिक जाँच हुई",
      not_applicable: "कोई लिंक नहीं मिला",
      not_configured: "सेवा जुड़ी नहीं है",
      not_available: "उपलब्ध नहीं",
    },
    recommendations: "क्या सत्यापित करें",
    readingFile: "इस डिवाइस पर फ़ाइल पढ़ी जा रही है…",
    rateLimited: "बहुत सारे अनुरोध आ गए हैं। एक मिनट बाद फिर कोशिश करें।",
    notApplicable: "यहाँ लागू नहीं",
  },
} satisfies Record<Language, SharedScanCopy>;
