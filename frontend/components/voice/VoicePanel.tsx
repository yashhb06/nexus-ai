import { Mic, Square } from "lucide-react";
import { Button } from "@/components/common/ui";

export type VoiceState = "idle" | "listening" | "processing" | "speaking";

const TEXT: Record<VoiceState, string> = {
  idle: "Tap the microphone and ask your question",
  listening: "Listening. Your microphone is on",
  processing: "Working on your answer",
  speaking: "Reading the answer aloud",
};

/** The large control shown in voice mode. The recognised text stays editable below it. */
export function VoicePanel({
  state,
  onStart,
  onStopListening,
  onStopSpeaking,
}: {
  state: VoiceState;
  onStart: () => void;
  onStopListening: () => void;
  onStopSpeaking: () => void;
}) {
  const listening = state === "listening";
  return (
    <div className="flex flex-col items-center gap-3 pb-4">
      <button
        type="button"
        onClick={listening ? onStopListening : onStart}
        disabled={state === "processing"}
        aria-label={listening ? "Stop listening" : "Start listening"}
        aria-pressed={listening}
        className={`relative grid size-16 place-items-center rounded-full text-white transition-colors disabled:opacity-50 ${listening ? "bg-bad" : "bg-violet hover:bg-accent-strong"}`}
      >
        {listening && (
          <span className="bg-bad absolute inset-0 animate-ping rounded-full opacity-30" aria-hidden />
        )}
        {listening ? <Square className="size-6" /> : <Mic className="size-7" />}
      </button>
      <p role="status" className="text-muted text-sm">
        {TEXT[state]}
      </p>
      {state === "speaking" && (
        <Button variant="secondary" onClick={onStopSpeaking}>
          <Square className="size-4" aria-hidden />
          Stop reading
        </Button>
      )}
    </div>
  );
}
