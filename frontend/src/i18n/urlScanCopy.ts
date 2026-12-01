import type { Language } from "./landingCopy";
import type { ScanFormCopy, ScanReportCopy } from "./scanCopy";

type UrlScanCopy = ScanFormCopy & ScanReportCopy & { host: string };

export const urlScanCopy = {
  en: {
    intro: "Check a suspicious link for warning signs in its address. TrustLens does not open the website.",
    formHeading: "Check a web address",
    label: "Web address",
    placeholder: "https://example.com",
    help: "Paste one link, such as https://example.com or example.com.",
    privacy: "TrustLens receives the link to run the check. It does not save it or send it to other services.",
    submit: "Check address",
    loading: "Checking the address…",
    waiting: "Submit a link to see the evidence and what you can verify.",
    assessment: { suspicious: "Suspicious address", inconclusive: "Inconclusive" },
    host: "Host checked",
    evidence: "Evidence",
    noEvidence: "The address checks found no common warning signs.",
    checks: "Checks performed",
    limitations: "What this check can’t tell you",
    errors: {
      url_required: "Enter a web address to check.",
      invalid_url: "Enter a valid HTTP or HTTPS address, such as example.com.",
      url_too_long: "Enter a link of 2,048 characters or fewer.",
      request_too_large: "The submission is too large. Try a shorter address.",
      invalid_request: "The scanner couldn’t read the request. Please try again.",
      service_unavailable: "The URL scanner is temporarily unavailable. Try again in a moment.",
    },
  },
  hi: {
    intro: "संदिग्ध लिंक के पते में चेतावनी के संकेत देखें। TrustLens वेबसाइट नहीं खोलता।",
    formHeading: "वेब पते की जाँच करें",
    label: "वेब पता",
    placeholder: "https://example.com",
    help: "एक लिंक पेस्ट करें, जैसे https://example.com या example.com।",
    privacy: "लिंक जाँच के लिए TrustLens को भेजा जाता है। उसे सहेजा नहीं जाता और किसी दूसरी सेवा को नहीं भेजा जाता।",
    submit: "पता जाँचें",
    loading: "पते की जाँच हो रही है…",
    waiting: "सबूत और क्या सत्यापित करें, यह देखने के लिए लिंक भेजें।",
    assessment: { suspicious: "संदिग्ध पता", inconclusive: "पक्का नतीजा नहीं" },
    host: "जाँचा गया होस्ट",
    evidence: "सबूत",
    noEvidence: "पते की जाँच में कोई आम चेतावनी संकेत नहीं मिला।",
    checks: "कौन-सी जाँच हुई",
    limitations: "इस जाँच से क्या पता नहीं चलता",
    errors: {
      url_required: "जाँच के लिए वेब पता भरें।",
      invalid_url: "सही HTTP या HTTPS पता भरें, जैसे example.com।",
      url_too_long: "2,048 वर्णों तक का लिंक भरें।",
      request_too_large: "भेजी गई सामग्री बहुत लंबी है। छोटा पता डालकर फिर कोशिश करें।",
      invalid_request: "स्कैनर अनुरोध पढ़ नहीं पाया। फिर कोशिश करें।",
      service_unavailable: "लिंक की जाँच अभी उपलब्ध नहीं है। थोड़ी देर में फिर कोशिश करें।",
    },
  },
} satisfies Record<Language, UrlScanCopy>;
