export type Language = "en" | "hi";
type Scanner = "url" | "message" | "call" | "email" | "qr";

export interface SafetyFlowCopy {
  caption: string;
  inputs: string;
  link: string;
  message: string;
  transcript: string;
  engineDetail: string;
  result: string;
  resultDetail: string;
}

interface LandingCopy {
  skip: string;
  navigation: string;
  openMenu: string;
  closeMenu: string;
  scanners: string;
  methodology: string;
  changeLanguage: string;
  theme: { light: string; dark: string };
  eyebrow: string;
  headline: [string, string];
  intro: string;
  explore: string;
  flow: SafetyFlowCopy;
  scannerHeading: string;
  previewNote: string;
  openScanner: Record<Scanner, string>;
  briefs: Record<Scanner, { title: string; description: string; scope: string }>;
  methodHeading: string;
  methodIntro: string;
  methodNotes: { title: string; description: string }[];
  footerNote: string;
  backToTop: string;
}

export const landingCopy = {
  en: {
    skip: "Skip to content",
    navigation: "Main navigation",
    openMenu: "Open navigation",
    closeMenu: "Close navigation",
    scanners: "Scanners",
    methodology: "How it works",
    changeLanguage: "Read in Hindi",
    theme: { light: "Switch to light mode", dark: "Switch to dark mode" },
    eyebrow: "Scam intelligence for India",
    headline: ["Pause. Check.", "Then decide."],
    intro: "An unexpected message, link, or call can be hard to judge. TrustLens helps you spot the warning signs and decide what to verify before you respond.",
    explore: "Explore the scanners",
    flow: {
      caption: "How an input becomes a safety result",
      inputs: "Input sources",
      link: "Link",
      message: "Message",
      transcript: "Transcript",
      engineDetail: "Checks for warning signs",
      result: "Safety result",
      resultDetail: "Evidence and what to verify",
    },
    scannerHeading: "What do you want to check?",
    previewNote: "Check a web address, an SMS or chat message, a written call transcript, an email, or a QR code.",
    openScanner: {
      url: "Check a link", message: "Check a message", call: "Check a transcript",
      email: "Check an email", qr: "Check a QR code",
    },
    briefs: {
      url: {
        title: "URL check",
        description: "Inspect a suspicious address for warning signs without opening the destination.",
        scope: "Web links",
      },
      message: {
        title: "Message check",
        description: "Review an SMS or chat message for pressure tactics, unusual payment requests, or requests to share a code.",
        scope: "SMS and chat",
      },
      call: {
        title: "Call transcript",
        description: "Review what was said on a call for signs of impersonation, threats, or pressure to move money.",
        scope: "Written transcripts",
      },
      email: {
        title: "Email check",
        description: "Review an email for suspicious sender details, requests and attachment types without loading remote content.",
        scope: "Email text and .eml",
      },
      qr: {
        title: "QR check",
        description: "Decode a QR image on this device, review the text it contains, and check the destination before you use it.",
        scope: "QR images",
      },
    },
    methodHeading: "See what raised the flag.",
    methodIntro: "A TrustLens report will show why a check flagged something, which sources were checked, and what you can verify yourself.",
    methodNotes: [
      {
        title: "Evidence you can trace",
        description: "Reports will distinguish patterns in your input, TrustLens model findings, and matches from reputation databases.",
      },
      {
        title: "You choose what to share",
        description: "Before an external lookup, the scanner will explain what would be shared and ask for your consent.",
      },
    ],
    footerNote: "A check can surface warning signs. It cannot confirm who contacted you or guarantee that a link is safe.",
    backToTop: "Back to top",
  },
  hi: {
    skip: "मुख्य सामग्री पर जाएँ",
    navigation: "मुख्य नेविगेशन",
    openMenu: "नेविगेशन खोलें",
    closeMenu: "नेविगेशन बंद करें",
    scanners: "जाँच के टूल",
    methodology: "यह कैसे काम करता है",
    changeLanguage: "अंग्रेज़ी में पढ़ें",
    theme: { light: "लाइट मोड चालू करें", dark: "डार्क मोड चालू करें" },
    eyebrow: "भारत में ऑनलाइन ठगी की पहचान",
    headline: ["रुकें। जाँचें।", "फिर तय करें।"],
    intro: "अचानक आए मैसेज, लिंक या कॉल पर भरोसा करना मुश्किल हो सकता है। TrustLens चेतावनी के संकेत पहचानने में मदद करता है, ताकि आप जवाब देने से पहले तय कर सकें कि क्या जाँचना है।",
    explore: "जाँच के टूल देखें",
    flow: {
      caption: "जाँच की सामग्री से नतीजे तक",
      inputs: "जाँच की सामग्री",
      link: "लिंक",
      message: "मैसेज",
      transcript: "कॉल का टेक्स्ट",
      engineDetail: "संदिग्ध संकेतों की जाँच",
      result: "जाँच का नतीजा",
      resultDetail: "सबूत और क्या सत्यापित करें",
    },
    scannerHeading: "आप क्या जाँचना चाहते हैं?",
    previewNote: "लिंक, SMS या चैट मैसेज, कॉल की लिखित बातचीत, ईमेल या QR कोड की जाँच करें।",
    openScanner: {
      url: "लिंक जाँचें", message: "मैसेज जाँचें", call: "कॉल की बातचीत जाँचें",
      email: "ईमेल जाँचें", qr: "QR जाँचें",
    },
    briefs: {
      url: {
        title: "लिंक की जाँच",
        description: "लिंक खोले बिना उसके पते में संदिग्ध संकेत देखें।",
        scope: "वेब लिंक",
      },
      message: {
        title: "मैसेज की जाँच",
        description: "SMS या चैट में जल्दबाज़ी का दबाव, अनपेक्षित भुगतान की माँग या कोड साझा करने का अनुरोध देखें।",
        scope: "SMS और चैट",
      },
      call: {
        title: "कॉल की लिखित बातचीत",
        description: "कॉल पर कही गई बातों में झूठी पहचान, धमकी या पैसे भेजने के दबाव के संकेत देखें।",
        scope: "लिखित बातचीत",
      },
      email: {
        title: "ईमेल की जाँच",
        description: "भेजने वाले की जानकारी, अनुरोध और अटैचमेंट के प्रकार देखें; बाहरी सामग्री लोड किए बिना।",
        scope: "ईमेल टेक्स्ट और .eml",
      },
      qr: {
        title: "QR की जाँच",
        description: "QR की तस्वीर इसी डिवाइस पर पढ़ें, उसमें मौजूद टेक्स्ट देखें और इस्तेमाल से पहले पते की जाँच करें।",
        scope: "QR तस्वीरें",
      },
    },
    methodHeading: "देखें कि किस बात पर शक हुआ।",
    methodIntro: "TrustLens की रिपोर्ट बताएगी कि किस संकेत पर शक हुआ, किन स्रोतों की जाँच हुई और क्या आप खुद सत्यापित कर सकते हैं।",
    methodNotes: [
      {
        title: "हर संकेत का स्रोत",
        description: "रिपोर्ट आपकी सामग्री में मिले संकेतों, TrustLens मॉडल के निष्कर्षों और बाहरी डेटाबेस में मिले रिकॉर्ड को अलग-अलग दिखाएगी।",
      },
      {
        title: "क्या साझा करना है, आप तय करें",
        description: "बाहरी सेवा से जाँच करने से पहले टूल बताएगा कि कौन-सी जानकारी भेजी जाएगी और आपकी अनुमति माँगेगा।",
      },
    ],
    footerNote: "जाँच से संदिग्ध संकेत मिल सकते हैं। इससे संपर्क करने वाले की पहचान या लिंक की सुरक्षा की पुष्टि नहीं होती।",
    backToTop: "ऊपर जाएँ",
  },
} satisfies Record<Language, LandingCopy>;
