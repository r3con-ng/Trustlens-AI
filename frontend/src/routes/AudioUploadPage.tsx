import { AudioIntakePage } from "../components/AudioIntakePage";
import type { Language } from "../i18n/landingCopy";

export function AudioUploadPage({ language }: { language: Language }) {
  return <AudioIntakePage language={language} />;
}
