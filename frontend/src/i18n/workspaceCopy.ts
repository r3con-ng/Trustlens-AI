import type { ScanReportData } from "../services/analysis";
import type { Feedback } from "../services/workspace";
import { emailScanCopy, qrScanCopy } from "./expandedScanCopy";
import { landingCopy, type Language } from "./landingCopy";
import { sharedTextReportCopy, type ScanReportCopy } from "./scanCopy";

export const workspaceCopy = {
  en: {
    dashboard: "Dashboard", history: "Scan history", settings: "Privacy settings", about: "About these checks",
    dashboardIntro: "Choose a scanner and see which threat intelligence is available.",
    sourceTitle: "URLhaus snapshot",
    sourceStatus: { current: "Current", unavailable: "Unavailable or out of date", not_configured: "Not configured" },
    sourceEntries: "Addresses in snapshot", sourceUpdated: "Last updated",
    loading: "Loading…", loadFailed: "Couldn’t load this information. Try again.",
    actionFailed: "Couldn’t update this report. Try again.", retry: "Try again",
    settingsIntro: "Control what TrustLens saves and which checks may use an external service. Use the controls above for theme and language.",
    saveReports: "Save future reports in this browser’s history",
    historyPrivacy: "Off by default. Saved reports include the assessment and findings without submitted text, email addresses or link destinations. Clearing this site’s browser data removes your access. Up to 50 reports are kept for 30 days.",
    explanations: "Use OpenRouter to prioritize findings",
    explanationPrivacy: "Only configured free-tier model IDs ending in :free are accepted. When enabled, OpenRouter receives predefined finding codes, sources and severity levels—not your submitted text or destination—and cannot change the assessment. Free-model availability and quotas may vary.",
    notConfigured: "This service isn’t configured on the server.",
    storageError: "This browser couldn’t save the preference.",
    historyIntro: "Open or delete reports saved from this browser. Submitted content and destinations are omitted.",
    historyEmpty: "There are no saved reports.",
    noHistoryKey: "No history has been set up in this browser.",
    openReport: "View report", deleteAll: "Delete all reports", deleteReport: "Delete this report",
    deleteAllConfirm: "Delete all reports saved by this browser?", deleteReportConfirm: "Delete this report?",
    unavailable: "This report is unavailable, expired, or belongs to a different browser.",
    saved: "Saved to scan history.", saveFailed: "This scan ran, but the report couldn’t be saved.",
    feedbackTitle: "Was this report useful?",
    feedback: { helpful: "Helpful", too_strong: "Too strong", missed_warning: "Missed a warning" },
    feedbackDone: "Feedback saved for review.",
    methodIntro: "See how the scanners reach an assessment, and what remains unverified.",
    method: [
      { title: "What the scanners check", body: "Rules check addresses, wording, and email metadata. When URLhaus is current, an exact address match adds evidence of a known malware listing. An inconclusive result never establishes safety." },
      { title: "How models and explanations are used", body: "The bundled URL and SMS models are evaluated in the background. Their signals do not affect reports. If enabled, OpenRouter can prioritize evidence that the scanner already found. Only configured free-tier model IDs ending in :free are accepted." },
      { title: "What TrustLens keeps", body: "Scan inputs are processed for the request. History is optional and omits submitted content and destinations. QR images are decoded on the device." },
    ],
    sourceLabels: { rule_engine: "Scan rules", urlhaus: "URLhaus", trustlens_model: "TrustLens model" },
    assessment: { suspicious: "Suspicious", inconclusive: "Inconclusive" },
    report: { evidence: "Findings", noEvidence: "No common warning signs were found." },
  },
  hi: {
    dashboard: "डैशबोर्ड", history: "जाँच का इतिहास", settings: "गोपनीयता सेटिंग", about: "इन जाँचों के बारे में",
    dashboardIntro: "जाँच का टूल चुनें और देखें कि खतरों की कौन-सी जानकारी उपलब्ध है।",
    sourceTitle: "URLhaus की सूची",
    sourceStatus: { current: "अभी की सूची", unavailable: "उपलब्ध नहीं या पुरानी", not_configured: "सेवा जुड़ी नहीं है" },
    sourceEntries: "सूची में पते", sourceUpdated: "आख़िरी अपडेट",
    loading: "लोड हो रहा है…", loadFailed: "जानकारी लोड नहीं हुई। फिर कोशिश करें।",
    actionFailed: "रिपोर्ट अपडेट नहीं हो सकी। फिर कोशिश करें।", retry: "फिर कोशिश करें",
    settingsIntro: "तय करें कि TrustLens क्या सेव करे और किन जाँचों में बाहरी सेवा इस्तेमाल हो। थीम और भाषा के लिए ऊपर के बटन इस्तेमाल करें।",
    saveReports: "नई रिपोर्ट इस ब्राउज़र के इतिहास में सेव करें",
    historyPrivacy: "शुरू में बंद है। सेव की गई रिपोर्ट में नतीजा और संकेत रहते हैं। दिया गया टेक्स्ट, ईमेल पते और लिंक के पते सेव नहीं होते। इस साइट का ब्राउज़र डेटा मिटाने पर रिपोर्ट नहीं खुलेंगी। अधिकतम 50 रिपोर्ट 30 दिनों तक रखी जाती हैं।",
    explanations: "संकेतों की प्राथमिकता तय करने के लिए OpenRouter इस्तेमाल करें",
    explanationPrivacy: "सिर्फ़ :free पर समाप्त होने वाले कॉन्फ़िगर किए गए free-tier मॉडल स्वीकार किए जाते हैं। यह सेटिंग चालू होने पर OpenRouter को केवल पहले से तय संकेत कोड, स्रोत और गंभीरता मिलती है—आपका टेक्स्ट या लिंक नहीं। यह नतीजा नहीं बदल सकता। Free मॉडल की उपलब्धता और सीमा बदल सकती है।",
    notConfigured: "यह सेवा सर्वर पर सेट नहीं है।",
    storageError: "ब्राउज़र यह सेटिंग सेव नहीं कर सका।",
    historyIntro: "इस ब्राउज़र से सेव हुई रिपोर्ट खोलें या हटाएँ। इनमें दिया गया टेक्स्ट या लिंक के पते नहीं होते।",
    historyEmpty: "कोई रिपोर्ट सेव नहीं है।",
    noHistoryKey: "इस ब्राउज़र में इतिहास सेट नहीं है।",
    openReport: "रिपोर्ट देखें", deleteAll: "सभी रिपोर्ट हटाएँ", deleteReport: "यह रिपोर्ट हटाएँ",
    deleteAllConfirm: "इस ब्राउज़र से सेव हुई सभी रिपोर्ट हटाएँ?", deleteReportConfirm: "यह रिपोर्ट हटाएँ?",
    unavailable: "रिपोर्ट उपलब्ध नहीं है, उसकी समय-सीमा खत्म हो गई है या वह किसी दूसरे ब्राउज़र की है।",
    saved: "जाँच के इतिहास में सेव हुई।", saveFailed: "जाँच पूरी हुई, लेकिन रिपोर्ट सेव नहीं हो सकी।",
    feedbackTitle: "क्या यह रिपोर्ट काम आई?",
    feedback: { helpful: "काम आई", too_strong: "चेतावनी ज़रूरत से ज़्यादा थी", missed_warning: "एक चेतावनी छूट गई" },
    feedbackDone: "फ़ीडबैक समीक्षा के लिए सेव हुआ।",
    methodIntro: "देखें कि स्कैनर किस आधार पर नतीजा देते हैं और किन बातों की पुष्टि नहीं हो पाती।",
    method: [
      { title: "स्कैनर क्या जाँचते हैं", body: "नियम वेब पते, शब्द और ईमेल की जानकारी जाँचते हैं। URLhaus की मौजूदा सूची में हूबहू पता मिलने पर मैलवेयर की सूची का संकेत जुड़ता है। पक्का नतीजा न मिलने से सुरक्षा की पुष्टि नहीं होती।" },
      { title: "मॉडल और व्याख्या का इस्तेमाल", body: "URL और SMS मॉडल की जाँच पृष्ठभूमि में होती है। उनके संकेत रिपोर्ट नहीं बदलते। सेटिंग चालू होने पर OpenRouter पहले से मिले संकेतों की प्राथमिकता तय कर सकता है। केवल :free पर समाप्त होने वाले free-tier मॉडल स्वीकार किए जाते हैं।" },
      { title: "TrustLens क्या रखता है", body: "दिया गया टेक्स्ट अनुरोध के दौरान जाँचा जाता है। इतिहास वैकल्पिक है और उसमें दिया गया टेक्स्ट या लिंक के पते नहीं रहते। QR की तस्वीर डिवाइस पर पढ़ी जाती है।" },
    ],
    sourceLabels: { rule_engine: "जाँच के नियम", urlhaus: "URLhaus", trustlens_model: "TrustLens मॉडल" },
    assessment: { suspicious: "संदिग्ध", inconclusive: "पक्का नतीजा नहीं" },
    report: { evidence: "मिले संकेत", noEvidence: "कोई आम चेतावनी संकेत नहीं मिला।" },
  },
} satisfies Record<Language, {
  [label: string]: unknown;
  feedback: Record<Feedback, string>;
  sourceLabels: Record<ScanReportData["indicators"][number]["source"], string>;
  assessment: ScanReportCopy["assessment"];
}>;

export function scanTitle(language: Language, type: ScanReportData["scan_type"]) {
  const { briefs } = landingCopy[language];
  return {
    url: briefs.url.title, message: briefs.message.title, call_transcript: briefs.call.title,
    email: emailScanCopy[language].title, qr: qrScanCopy[language].title,
  }[type];
}

export function savedReportCopy(language: Language): ScanReportCopy {
  const copy = workspaceCopy[language];
  return { ...sharedTextReportCopy[language], ...copy.report, assessment: copy.assessment };
}
