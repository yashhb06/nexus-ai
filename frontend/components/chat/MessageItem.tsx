"use client";

import { Check, Copy, Database, ShieldAlert, Square, TriangleAlert, Volume2 } from "lucide-react";
import { useState } from "react";
import { LogoMark } from "@/components/common/Logo";
import { Badge } from "@/components/common/ui";
import type { Message } from "@/hooks/useChat";
import { formatTime, plainText, toolLabel } from "@/lib/format";
import { Markdown } from "./Markdown";
import { Sources } from "./Sources";

const action =
  "text-muted hover:bg-canvas hover:text-ink inline-flex min-h-8 items-center gap-1.5 rounded-md px-2 text-xs transition-colors";

export function MessageItem({
  message,
  speaking,
  onSpeak,
  onStop,
}: {
  message: Message;
  speaking: boolean;
  onSpeak?: () => void;
  onStop: () => void;
}) {
  const [copied, setCopied] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [activeSource, setActiveSource] = useState<number | null>(null);

  if (message.role === "user") {
    return (
      <li className="animate-rise ml-auto w-fit max-w-[85%] sm:max-w-[75%]">
        <div className="bg-navy-900 rounded-2xl rounded-br-md px-4 py-2.5 text-[15px] leading-relaxed whitespace-pre-wrap text-white">
          <span className="sr-only">You said: </span>
          {message.content}
        </div>
        <time dateTime={message.createdAt} className="text-muted mt-1 block text-right text-xs">
          {formatTime(message.createdAt)}
        </time>
      </li>
    );
  }

  const blocked = message.outcome === "blocked" || message.outcome === "unauthorized";
  async function copy() {
    try {
      await navigator.clipboard.writeText(plainText(message.content));
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false); // clipboard access denied; the text can still be selected
    }
  }

  return (
    <li className="animate-rise flex gap-3">
      <LogoMark className="mt-0.5 hidden size-8 shrink-0 sm:block" />
      <div className="min-w-0 flex-1">
        <div className="mb-1 flex items-center gap-2 text-xs">
          <span className="font-semibold">NEXUS AI</span>
          <time dateTime={message.createdAt} className="text-muted">
            {formatTime(message.createdAt)}
          </time>
        </div>
        <div className="border-line bg-surface rounded-2xl rounded-tl-md border px-4 py-3">
          <div className="mb-2 flex flex-wrap gap-2 empty:hidden">
            {blocked && (
              <Badge tone="bad">
                <ShieldAlert className="size-3.5" aria-hidden />
                Blocked for security
              </Badge>
            )}
            {message.outcome === "error" && (
              <Badge tone="warn">
                <TriangleAlert className="size-3.5" aria-hidden />
                Not completed
              </Badge>
            )}
            {message.tools?.map((t, i) => (
              <Badge key={i} tone={t.status === "success" ? "accent" : "warn"}>
                <Database className="size-3.5" aria-hidden />
                {toolLabel(t.name)}
                {t.status === "error" && " failed"}
              </Badge>
            ))}
          </div>
          <Markdown
            text={message.content}
            onCite={(number) => {
              setSourcesOpen(true);
              setActiveSource(number);
            }}
          />
          {Boolean(message.piiRedacted?.length) && (
            <p className="text-muted mt-3 text-xs">
              Personal details in your message were removed before processing.
            </p>
          )}
          {Boolean(message.citations?.length) && (
            <Sources
              citations={message.citations ?? []}
              open={sourcesOpen}
              active={activeSource}
              onToggle={(open) => {
                setSourcesOpen(open);
                setActiveSource(null);
              }}
            />
          )}
        </div>
        <div className="mt-1 flex gap-1">
          <button type="button" className={action} onClick={copy}>
            {copied ? <Check className="size-3.5" /> : <Copy className="size-3.5" />}
            {copied ? "Copied" : "Copy"}
          </button>
          {onSpeak && (
            <button type="button" className={action} onClick={speaking ? onStop : onSpeak}>
              {speaking ? <Square className="size-3.5" /> : <Volume2 className="size-3.5" />}
              {speaking ? "Stop" : "Listen"}
            </button>
          )}
        </div>
      </div>
    </li>
  );
}
