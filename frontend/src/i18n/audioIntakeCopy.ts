import type { ScanErrorCode } from "../services/analysis";
import type { Language } from "./landingCopy";

type AudioIntakeCopy = {
  back: string;
  pageTitle: string;
  intro: string;
  unavailableTitle: string;
  unavailableDetail: string;
  formHeading: string;
  fileLabel: string;
  help: string;
  consentLabel: string;
  consentHelp: string;
  privacy: string;
  submit: string;
  loading: string;
  waiting: string;
  resultHeading: string;
  validationHeading: string;
  formatLabel: string;
  sizeLabel: string;
  consentConfirmed: string;
  limitationsHeading: string;
  recommendationsHeading: string;
  openTranscriptScanner: string;
  errors: Record<"invalid_request" | "service_unavailable", string> & Partial<Record<ScanErrorCode, string>>;
};

export const audioIntakeCopy: Record<Language, AudioIntakeCopy> = {
  en: {
    back: "Back to scanners",
    pageTitle: "Audio intake",
    intro: "A bounded first step for audio: check the file format and give explicit consent before any future local transcription. No speech-to-text model is bundled or enabled yet.",
    unavailableTitle: "Audio transcription is not available",
    unavailableDetail: "This release validates the file container only. It does not decode or listen to the recording, generate a transcript, or score the audio for threats.",
    formHeading: "Validate an audio file",
    fileLabel: "Choose an audio file",
    help: "WAV, MP3, OGG, FLAC, M4A, or WebM, up to 4 MiB. The original filename is replaced before upload and no audio is stored.",
    consentLabel: "I consent to in-memory format validation of this file only",
    consentHelp: "No transcription, storage, or third-party service is used. The server may briefly spool large uploads to temporary storage before discarding them.",
    privacy: "Only the container signature, size, and your consent are checked. No microphone access, no playback, no external lookups.",
    submit: "Validate audio file",
    loading: "Checking the file format…",
    waiting: "Choose a file and give explicit consent to see the validation result.",
    resultHeading: "Audio intake result",
    validationHeading: "File validation",
    formatLabel: "Container",
    sizeLabel: "Size",
    consentConfirmed: "Explicit consent recorded",
    limitationsHeading: "What this check can’t tell you",
    recommendationsHeading: "What to do next",
    openTranscriptScanner: "Open the call transcript scanner",
    errors: {
      invalid_request: "The scanner couldn’t read the request. Please try again.",
      service_unavailable: "Audio intake is temporarily unavailable. Try again in a moment.",
      consent_required: "Tick the consent box before validating an audio file.",
      audio_required: "Choose an audio file to validate.",
      audio_empty: "The audio file is empty or too short to check.",
      audio_too_large: "Choose an audio file of 4 MiB or smaller.",
      audio_unsupported: "Only WAV, MP3, OGG, FLAC, M4A, and WebM audio containers are supported.",
      request_too_large: "The submission is too large. Try a smaller audio file.",
      rate_limited: "Too many requests. Wait a minute and try again.",
    },
  },
  hi: {
    back: "जाँच के टूल पर लौटें",
    pageTitle: "ऑडियो जाँच",
    intro: "ऑडियो के लिए सीमित पहला चरण: किसी भविष्य की स्थानीय ट्रांसक्रिप्शन से पहले फ़ाइल का प्रारूप जाँचें और स्पष्ट अनुमति दें। अभी कोई ऑडियो-से-टेक्स्ट मॉडल शामिल या सक्रिय नहीं है।",
    unavailableTitle: "ऑडियो ट्रांसक्रिप्शन उपलब्ध नहीं है",
    unavailableDetail: "इस संस्करण में केवल फ़ाइल का कंटेनर जाँचा जाता है। रिकॉर्डिंग को डिकोड या सुना नहीं जाता, कोई ट्रांसक्रिप्ट नहीं बनता और ऑडियो का खतरा आकलन नहीं होता।",
    formHeading: "ऑडियो फ़ाइल की जाँच",
    fileLabel: "ऑडियो फ़ाइल चुनें",
    help: "WAV, MP3, OGG, FLAC, M4A या WebM, अधिकतम 4 MiB। अपलोड से पहले मूल फ़ाइल का नाम बदल दिया जाता है और ऑडियो सहेजा नहीं जाता।",
    consentLabel: "मैं केवल इस फ़ाइल के प्रारूप की मेमोरी में जाँच की अनुमति देता/देती हूँ",
    consentHelp: "कोई ट्रांसक्रिप्शन, संग्रहण या तीसरी सेवा नहीं है। बड़ी फ़ाइलें सर्वर पर थोड़े समय के लिए अस्थायी संग्रहण में हो सकती हैं, फिर हटा दी जाती हैं।",
    privacy: "केवल कंटेनर हस्ताक्षर, आकार और आपकी अनुमति जाँची जाती है। न माइक्रोफ़ोन, न प्लेबैक, न बाहरी लुकअप।",
    submit: "ऑडियो फ़ाइल जाँचें",
    loading: "फ़ाइल का प्रारूप जाँचा जा रहा है…",
    waiting: "जाँच का नतीजा देखने के लिए फ़ाइल चुनें और स्पष्ट अनुमति दें।",
    resultHeading: "ऑडियो जाँच का नतीजा",
    validationHeading: "फ़ाइल की जाँच",
    formatLabel: "कंटेनर",
    sizeLabel: "आकार",
    consentConfirmed: "स्पष्ट अनुमति दर्ज हुई",
    limitationsHeading: "इस जाँच से क्या पता नहीं चलता",
    recommendationsHeading: "आगे क्या करें",
    openTranscriptScanner: "कॉल ट्रांसक्रिप्ट जाँच खोलें",
    errors: {
      invalid_request: "स्कैनर अनुरोध पढ़ नहीं पाया। फिर कोशिश करें।",
      service_unavailable: "ऑडियो जाँच अभी उपलब्ध नहीं है। थोड़ी देर में फिर कोशिश करें।",
      consent_required: "फ़ाइल जाँचने से पहले अनुमति का बॉक्स चिह्नित करें।",
      audio_required: "जाँच के लिए ऑडियो फ़ाइल चुनें।",
      audio_empty: "ऑडियो फ़ाइल खाली है या जाँच के लिए बहुत छोटी है।",
      audio_too_large: "4 MiB या उससे छोटी ऑडियो फ़ाइल चुनें।",
      audio_unsupported: "केवल WAV, MP3, OGG, FLAC, M4A और WebM ऑडियो कंटेनर समर्थित हैं।",
      request_too_large: "भेजी गई सामग्री बहुत बड़ी है। छोटी ऑडियो फ़ाइल आज़माएँ।",
      rate_limited: "बहुत सारे अनुरोध आ गए हैं। एक मिनट बाद फिर कोशिश करें।",
    },
  },
} satisfies Record<Language, AudioIntakeCopy>;
