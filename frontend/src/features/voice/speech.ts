import type { Language } from "@/lib/api/sessions";

const preferredLanguages: Record<Language, string[]> = {
  en: ["en-in", "en"],
  hi: ["hi-in", "hi"],
  ta: ["ta-in", "ta"],
  hinglish: ["hi-in", "hi", "en-in", "en"],
  tanglish: ["ta-in", "ta", "en-in", "en"],
};

export const SPEECH_STOPPED = "doubtmap:speech-stopped";

export function selectVoice<T extends { lang: string }>(voices: T[], language: Language): T | undefined {
  for (const locale of preferredLanguages[language]) {
    const match = voices.find((voice) => voice.lang.toLowerCase() === locale)
      ?? (!locale.includes("-") ? voices.find((voice) => voice.lang.toLowerCase().startsWith(`${locale}-`)) : undefined);
    if (match) return match;
  }
}

export function stopSpeech(): void {
  if (typeof window === "undefined") return;
  window.speechSynthesis?.cancel();
  window.dispatchEvent(new Event(SPEECH_STOPPED));
}
