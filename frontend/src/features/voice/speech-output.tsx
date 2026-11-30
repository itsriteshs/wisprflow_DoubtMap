"use client";

import { useEffect, useRef, useState } from "react";
import type { Language } from "@/lib/api/sessions";
import { secondary } from "@/features/sessions/ui";
import { selectVoice, SPEECH_STOPPED, stopSpeech } from "./speech";

export function SpeechOutput({ text, language }: { text: string; language: Language }) {
  const [voices, setVoices] = useState<SpeechSynthesisVoice[] | null>(null);
  const [message, setMessage] = useState("");
  const [playing, setPlaying] = useState(false);
  const current = useRef<SpeechSynthesisUtterance | null>(null);
  const voice = voices && selectVoice(voices, language);

  useEffect(() => {
    const synth = window.speechSynthesis;
    const refresh = () => setVoices(synth && "SpeechSynthesisUtterance" in window ? synth.getVoices().filter((voice) => voice.localService) : []);
    const stopped = () => {
      current.current = null;
      setPlaying(false);
    };
    const load = setTimeout(refresh, 0);
    synth?.addEventListener("voiceschanged", refresh);
    window.addEventListener(SPEECH_STOPPED, stopped);
    return () => {
      clearTimeout(load);
      synth?.removeEventListener("voiceschanged", refresh);
      window.removeEventListener(SPEECH_STOPPED, stopped);
      if (current.current) stopSpeech();
      current.current = null;
    };
  }, [language, text]);

  function replay() {
    if (!voice) return;
    stopSpeech();
    setMessage("");
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.voice = voice;
    utterance.lang = voice.lang;
    current.current = utterance;
    const finish = () => {
      if (current.current !== utterance) return;
      current.current = null;
      setPlaying(false);
    };
    utterance.onend = finish;
    utterance.onerror = () => {
      if (current.current !== utterance) return;
      setMessage("Playback failed. The text is still available.");
      finish();
    };
    try {
      setPlaying(true);
      window.speechSynthesis.speak(utterance);
    } catch {
      setMessage("Playback failed. The text is still available.");
      finish();
    }
  }

  return (
    <div className="space-y-2">
      <p className="whitespace-pre-wrap">{text}</p>
      <div className="flex flex-wrap gap-2">
        <button className={secondary} type="button" onClick={replay} disabled={!voice}>Replay</button>
        <button className={secondary} type="button" onClick={stopSpeech} disabled={!playing}>Stop playback</button>
      </div>
      <p className="text-sm text-slate-600" role="status">
        {message || (voices === null ? "Checking available device voices…" : voice
          ? `Device voice ${voice.lang}${language === "hinglish" || language === "tanglish" ? " for mixed-language playback" : ""}`
          : "No matching speech voice is available on this browser. Read the text above.")}
      </p>
    </div>
  );
}
