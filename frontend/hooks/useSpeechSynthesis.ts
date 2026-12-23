"use client";

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { plainText } from "@/lib/format";

const never = () => () => {};

/** Browser text-to-speech. `speakingId` says which message is being read. */
export function useSpeechSynthesis(language: string, rate: number) {
  const supported = useSyncExternalStore(
    never,
    () => "speechSynthesis" in window,
    () => true,
  );
  const [speakingId, setSpeakingId] = useState<string | null>(null);

  const stop = useCallback(() => {
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    setSpeakingId(null);
  }, []);

  useEffect(
    () => () => {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
    },
    [],
  );

  const speak = useCallback(
    (id: string, markdown: string) => {
      if (!("speechSynthesis" in window)) return;
      window.speechSynthesis.cancel();
      const utterance = new SpeechSynthesisUtterance(plainText(markdown));
      utterance.lang = language;
      utterance.rate = rate;
      const finish = () => setSpeakingId((current) => (current === id ? null : current));
      utterance.onend = finish;
      utterance.onerror = finish;
      setSpeakingId(id);
      window.speechSynthesis.speak(utterance);
    },
    [language, rate],
  );

  return { supported, speakingId, speak, stop };
}
