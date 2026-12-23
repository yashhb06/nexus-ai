"use client";

import { ArrowUp, Keyboard, Mic, MicOff, Square, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { LogoMark } from "@/components/common/Logo";
import { Badge, Button, ErrorState, Loading } from "@/components/common/ui";
import { VoicePanel, type VoiceState } from "@/components/voice/VoicePanel";
import { useChat } from "@/hooks/useChat";
import { usePreferences } from "@/hooks/usePreferences";
import { useSpeechRecognition } from "@/hooks/useSpeechRecognition";
import { useSpeechSynthesis } from "@/hooks/useSpeechSynthesis";
import { SUGGESTIONS, takeQuestion } from "@/lib/suggestions";
import type { ChatReply } from "@/types/api";
import { MessageItem } from "./MessageItem";
import { ProgressIndicator } from "./ProgressIndicator";

const MAX_LENGTH = 2000;

export function ChatView() {
  const preferences = usePreferences();
  const [voiceMode, setVoiceMode] = useState(false);
  const [draft, setDraft] = useState("");
  const [dictated, setDictated] = useState(false);
  const [confirmClear, setConfirmClear] = useState(false);
  const input = useRef<HTMLTextAreaElement>(null);
  const end = useRef<HTMLDivElement>(null);

  const speech = useSpeechSynthesis(preferences.speechLanguage, preferences.speechRate);
  const { speak, stop: stopSpeaking } = speech;
  const readAloud = voiceMode || preferences.speakAnswers;

  const onReply = useCallback(
    (reply: ChatReply) => {
      if (readAloud) speak(String(reply.message_id), reply.answer);
      if (
        preferences.notifyWhenHidden &&
        document.hidden &&
        "Notification" in window &&
        Notification.permission === "granted"
      ) {
        new Notification("NEXUS AI", { body: "Your answer is ready." });
      }
    },
    [readAloud, speak, preferences.notifyWhenHidden],
  );
  const chat = useChat(onReply);
  const { send, loading } = chat;

  const onTranscript = useCallback((text: string) => {
    setDraft(text.slice(0, MAX_LENGTH));
    setDictated(true);
  }, []);
  const recognition = useSpeechRecognition(preferences.speechLanguage, onTranscript);

  const submit = useCallback(
    (text: string, channel: "text" | "voice" = "text") => {
      recognition.stop();
      stopSpeaking();
      setDraft("");
      setDictated(false);
      void send(text, channel);
    },
    [recognition, stopSpeaking, send],
  );

  // A question handed over from the dashboard.
  useEffect(() => {
    if (loading) return;
    const question = takeQuestion();
    if (question) void send(question);
  }, [loading, send]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
    // The footer also changes height, which would otherwise cover the newest message.
  }, [chat.messages, chat.progress, chat.error, chat.stage, voiceMode, recognition.error]);

  function startListening() {
    stopSpeaking();
    recognition.start();
  }

  const busy = chat.progress !== null;
  const voiceState: VoiceState = recognition.listening
    ? "listening"
    : busy
      ? "processing"
      : speech.speakingId
        ? "speaking"
        : "idle";
  const canSend = Boolean(draft.trim()) && !busy && !recognition.listening;
  const quickReplies = busy
    ? []
    : chat.stage === "awaiting_confirmation"
      ? ["Confirm", "Cancel"]
      : chat.stage === "offered"
        ? ["Yes, create a ticket", "No, thanks"]
        : [];

  return (
    <div className="flex h-full flex-col">
      <header className="border-line bg-surface flex flex-wrap items-center gap-3 border-b px-5 py-3 lg:px-8">
        <h1 className="font-semibold">AI Assistant</h1>
        {chat.isMock && (
          <span title="Answers quote documents using keyword rules. Set LLM_PROVIDER=anthropic for Claude.">
            <Badge tone="warn">Demo mode: no AI model connected</Badge>
          </span>
        )}
        <div className="ml-auto flex items-center gap-2">
          <div role="group" aria-label="Input mode" className="bg-canvas flex rounded-lg p-1">
            {(
              [
                [false, "Text", Keyboard],
                [true, "Voice", Mic],
              ] as const
            ).map(([mode, name, Icon]) => (
              <button
                key={name}
                type="button"
                aria-pressed={voiceMode === mode}
                onClick={() => {
                  setVoiceMode(mode);
                  if (!mode) {
                    recognition.stop();
                    stopSpeaking();
                  }
                }}
                className={`flex min-h-8 items-center gap-1.5 rounded-md px-3 text-sm transition-colors ${voiceMode === mode ? "bg-surface font-medium shadow-sm" : "text-muted"}`}
              >
                <Icon className="size-4" aria-hidden />
                {name}
              </button>
            ))}
          </div>
          {confirmClear ? (
            <>
              <Button
                variant="secondary"
                onClick={() => {
                  setConfirmClear(false);
                  stopSpeaking();
                  void chat.clear();
                }}
              >
                Delete conversation
              </Button>
              <Button variant="ghost" onClick={() => setConfirmClear(false)}>
                Keep
              </Button>
            </>
          ) : (
            <Button
              variant="ghost"
              disabled={busy || chat.messages.length === 0}
              onClick={() => setConfirmClear(true)}
            >
              <Trash2 className="size-4" aria-hidden />
              Clear
            </Button>
          )}
        </div>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-3xl px-5 py-6">
          {loading ? (
            <Loading />
          ) : (
            <>
              {chat.messages.length === 0 && !busy && (
                <div className="py-8 sm:py-14">
                  <LogoMark className="size-12" />
                  <h2 className="mt-5 text-2xl font-semibold tracking-tight">How can I help?</h2>
                  <p className="text-muted mt-2 max-w-md">
                    I answer from company policies and your own records, and show my sources.
                  </p>
                  <div className="mt-6 grid gap-2 sm:grid-cols-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s}
                        type="button"
                        onClick={() => submit(s)}
                        className="border-line bg-surface hover:border-accent min-h-12 rounded-lg border px-4 py-2 text-left text-sm transition-colors"
                      >
                        {s}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              <ol aria-live="polite" aria-relevant="additions" className="space-y-6">
                {chat.messages.map((message) => (
                  <MessageItem
                    key={message.id}
                    message={message}
                    speaking={speech.speakingId === message.id}
                    onSpeak={
                      speech.supported ? () => speak(message.id, message.content) : undefined
                    }
                    onStop={stopSpeaking}
                  />
                ))}
                {chat.progress && <ProgressIndicator progress={chat.progress} />}
              </ol>
              {chat.error && (
                <div className="mt-6">
                  <ErrorState
                    message={chat.error.text}
                    onRetry={
                      chat.error.retry
                        ? () => void send(chat.error?.retry ?? "", "text", true)
                        : undefined
                    }
                  />
                </div>
              )}
            </>
          )}
          <div ref={end} />
        </div>
      </div>

      <div className="border-line bg-surface border-t">
        <div className="mx-auto max-w-3xl px-5 py-4">
          {quickReplies.length > 0 && (
            <div className="mb-3 flex flex-wrap gap-2">
              {quickReplies.map((reply, i) => (
                <Button
                  key={reply}
                  variant={i === 0 ? "primary" : "secondary"}
                  onClick={() => submit(i === 0 && reply !== "Confirm" ? "Yes, please" : reply)}
                >
                  {reply}
                </Button>
              ))}
            </div>
          )}
          {voiceMode && recognition.supported && (
            <VoicePanel
              state={voiceState}
              onStart={startListening}
              onStopListening={recognition.stop}
              onStopSpeaking={stopSpeaking}
            />
          )}
          {voiceMode && !recognition.supported && (
            <p role="status" className="bg-warn-soft text-warn mb-3 rounded-lg p-3 text-sm">
              This browser can&apos;t turn speech into text. Type your question below, or use Chrome
              or Edge for voice.
            </p>
          )}
          {recognition.error && (
            <div
              role="alert"
              className="bg-bad-soft text-bad mb-3 flex items-center gap-3 rounded-lg p-3 text-sm"
            >
              <MicOff className="size-4 shrink-0" aria-hidden />
              <p className="flex-1">{recognition.error}</p>
              <button type="button" aria-label="Dismiss" onClick={recognition.clearError}>
                <X className="size-4" />
              </button>
            </div>
          )}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (canSend) submit(draft, dictated ? "voice" : "text");
            }}
            className="border-line focus-within:border-accent flex items-end gap-1 rounded-xl border p-1.5 transition-colors"
          >
            <textarea
              ref={input}
              value={draft}
              rows={1}
              maxLength={MAX_LENGTH}
              onChange={(e) => {
                setDraft(e.target.value);
                if (!e.target.value) setDictated(false);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  if (canSend) submit(draft, dictated ? "voice" : "text");
                }
              }}
              aria-label="Your question"
              placeholder={recognition.listening ? "Listening…" : "Ask about HR or IT"}
              className="field-sizing-content max-h-40 min-h-10 min-w-0 flex-1 resize-none bg-transparent px-3 py-2 text-base outline-none sm:text-[15px]"
            />
            {!voiceMode && recognition.supported && (
              <button
                type="button"
                onClick={recognition.listening ? recognition.stop : startListening}
                disabled={busy}
                aria-label={recognition.listening ? "Stop listening" : "Speak your question"}
                aria-pressed={recognition.listening}
                className={`grid size-10 shrink-0 place-items-center rounded-lg transition-colors disabled:opacity-50 ${recognition.listening ? "bg-bad animate-pulse text-white" : "text-muted hover:bg-canvas"}`}
              >
                {recognition.listening ? <Square className="size-4" /> : <Mic className="size-5" />}
              </button>
            )}
            <button
              type="submit"
              disabled={!canSend}
              aria-label="Send"
              className="bg-accent hover:bg-accent-strong grid size-10 shrink-0 place-items-center rounded-lg text-white transition-colors disabled:opacity-40"
            >
              <ArrowUp className="size-5" />
            </button>
          </form>
          <p className="text-muted mt-2 text-xs">
            {dictated && draft
              ? "Check the recognised text, then send it."
              : "Answers may be incomplete. Check the source for important decisions."}
          </p>
        </div>
      </div>
    </div>
  );
}
