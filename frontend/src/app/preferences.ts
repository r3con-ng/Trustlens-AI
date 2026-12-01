type Preference = "theme" | "language" | "historyKey" | "saveReports" | "explanations";

export function readPreference(preference: Preference) {
  try {
    return localStorage.getItem(`trustlens.${preference}`);
  } catch {
    return null;
  }
}

export function savePreference(preference: Preference, value: string) {
  try {
    localStorage.setItem(`trustlens.${preference}`, value);
    return true;
  } catch {
    // The control still works for this visit when storage is unavailable.
    return false;
  }
}
