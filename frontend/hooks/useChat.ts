"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, streamChat } from "@/lib/api";
import type { ChatHistory, ChatReply, Citation, PendingStage, ToolActivity } from "@/types/api";

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  outcome?: string | null;
  citations?: Citation[];
  tools?: ToolActivity[];
  piiRedacted?: string[];
}

export interface Progress {
  step: string;
  tools: { name: string; status: "running" | "success" | "error" }[];
}

function stageAfter(reply: ChatReply): PendingStage {
  if (reply.outcome === "ticket_confirmation") return "awaiting_confirmation";
  if (reply.outcome === "ticket_details_needed") return "collecting";
  return reply.ticket_offered ? "offered" : null;
}

export function useChat(onReply: (reply: ChatReply) => void) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);
  const [progress, setProgress] = useState<Progress | null>(null);
  const [error, setError] = useState<{ text: string; retry?: string } | null>(null);
  const [stage, setStage] = useState<PendingStage>(null);
  const [isMock, setIsMock] = useState(false);
  const conversation = useRef<string | null>(null);
  const request = useRef<AbortController | null>(null);

  useEffect(() => {
    let current = true;
    api<ChatHistory>("/chat/history")
      .then((history) => {
        if (!current) return;
        conversation.current = history.conversation_id;
        setStage(history.pending_stage);
        setMessages(
          history.messages.map((m) => ({
            id: String(m.id),
            role: m.role,
            content: m.content,
            createdAt: m.created_at,
            outcome: m.outcome,
            citations: m.citations,
            tools: m.tool_calls,
          })),
        );
      })
      .catch((e: Error) => current && setError({ text: e.message }))
      .finally(() => current && setLoading(false));
    return () => {
      current = false;
      request.current?.abort();
    };
  }, []);

  const send = useCallback(
    async (text: string, channel: "text" | "voice" = "text", isRetry = false) => {
      const message = text.trim();
      if (!message || request.current) return;
      const controller = new AbortController();
      request.current = controller;
      setError(null);
      setProgress({ step: "input_validation", tools: [] });
      if (!isRetry) {
        setMessages((all) => [
          ...all,
          {
            id: `local-${Date.now()}`,
            role: "user",
            content: message,
            createdAt: new Date().toISOString(),
          },
        ]);
      }
      try {
        await streamChat(
          { message, conversation_id: conversation.current, channel },
          (event) => {
            if (event.type === "step") {
              setProgress((p) => ({ step: event.step, tools: p?.tools ?? [] }));
            } else if (event.type === "tool") {
              setProgress((p) => ({
                step: p?.step ?? "mcp_tools",
                tools: [
                  ...(p?.tools ?? []).filter((t) => t.name !== event.tool),
                  { name: event.tool, status: event.status },
                ],
              }));
            } else if (event.type === "error") {
              setError({ text: event.message, retry: message });
            } else {
              const reply = event.message;
              conversation.current = reply.conversation_id;
              setStage(stageAfter(reply));
              setIsMock(reply.is_mock);
              setMessages((all) => [
                ...all,
                {
                  id: String(reply.message_id),
                  role: "assistant",
                  content: reply.answer,
                  createdAt: reply.created_at,
                  outcome: reply.outcome,
                  citations: reply.citations,
                  tools: reply.tool_calls,
                  piiRedacted: reply.pii_redacted,
                },
              ]);
              onReply(reply);
            }
          },
          controller.signal,
        );
      } catch (e) {
        if (!controller.signal.aborted) {
          setError({ text: (e as Error).message, retry: message });
        }
      } finally {
        request.current = null;
        if (!controller.signal.aborted) setProgress(null);
      }
    },
    [onReply],
  );

  const clear = useCallback(async () => {
    const id = conversation.current;
    try {
      if (id) await api(`/chat/history?conversation_id=${id}`, "DELETE");
      conversation.current = null;
      setMessages([]);
      setStage(null);
      setError(null);
    } catch (e) {
      setError({ text: (e as Error).message });
    }
  }, []);

  return { messages, loading, progress, error, stage, isMock, send, clear };
}
