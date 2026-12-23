"use client";

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from "react";

interface RecognitionResultEvent {
  results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }>;
}
interface Recognition {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: RecognitionResultEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start(): void;
  stop(): void;
  abort(): void;
}
type RecognitionConstructor = new () => Recognition;

declare global {
  interface Window {
    SpeechRecognition?: RecognitionConstructor;
    webkitSpeechRecognition?: RecognitionConstructor;
  }
}

const ERRORS: Record<string, string> = {
  "not-allowed":
    "Microphone access is blocked. Allow it in your browser's site settings, or type instead.",
  "service-not-allowed": "Speech recognition is turned off in this browser. Please type instead.",
  "audio-capture": "No microphone was found. Connect one, or type instead.",
  "no-speech": "I didn't hear anything. Try again a little closer to the microphone.",
  network: "The browser's speech service can't be reached. Please type instead.",
  "language-not-supported": "This browser can't recognise the chosen language. Change it in Settings.",
};

const getConstructor = () => window.SpeechRecognition ?? window.webkitSpeechRecognition;
const never = () => () => {};

/** Browser speech-to-text. Audio is never sent to the NEXUS AI backend, only the text. */
export function useSpeechRecognition(language: string, onTranscript: (text: string) => void) {
  const supported = useSyncExternalStore(
    never,
    () => Boolean(getConstructor()),
    () => true,
  );
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recognition = useRef<Recognition | null>(null);

  useEffect(() => () => recognition.current?.abort(), []);

  const start = useCallback(() => {
    const Constructor = getConstructor();
    if (!Constructor || recognition.current) return;
    const session = new Constructor();
    session.lang = language;
    session.interimResults = true;
    session.continuous = false;
    session.onresult = (event) =>
      onTranscript(
        Array.from(event.results, (result) => result[0]?.transcript ?? "")
          .join(" ")
          .trim(),
      );
    session.onerror = ({ error: code }) => {
      if (code !== "aborted") {
        setError(ERRORS[code] ?? "Speech recognition failed. Try again, or type instead.");
      }
    };
    session.onend = () => {
      recognition.current = null;
      setListening(false);
    };
    setError(null);
    try {
      session.start();
      recognition.current = session;
      setListening(true);
    } catch {
      setError("The microphone couldn't be started. Try again, or type instead.");
    }
  }, [language, onTranscript]);

  const stop = useCallback(() => recognition.current?.stop(), []);
  const clearError = useCallback(() => setError(null), []);

  return { supported, listening, error, start, stop, clearError };
}
