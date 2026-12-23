import { Check, LoaderCircle, X } from "lucide-react";
import { LogoMark } from "@/components/common/Logo";
import type { Progress } from "@/hooks/useChat";
import { toolLabel } from "@/lib/format";

const STEPS: Record<string, string> = {
  input_validation: "Checking your message",
  injection_detection: "Checking your message",
  pii_input: "Removing personal details",
  scope_classification: "Understanding your question",
  intent_classification: "Understanding your question",
  rag_retrieval: "Searching company policies",
  mcp_tools: "Looking up your records",
  ticket_workflow: "Preparing your ticket",
  response_generation: "Writing the answer",
  output_validation: "Checking the answer against its sources",
  pii_redaction: "Finishing up",
  final_response: "Finishing up",
};

/** Real progress reported by the agent, not a timed animation. */
export function ProgressIndicator({ progress }: { progress: Progress }) {
  return (
    <li className="flex gap-3">
      <LogoMark className="mt-0.5 hidden size-8 shrink-0 sm:block" />
      <div className="border-line bg-surface space-y-2 rounded-2xl rounded-tl-md border px-4 py-3 text-sm">
        <p role="status" className="text-muted flex items-center gap-2">
          <LoaderCircle className="text-accent size-4 animate-spin" aria-hidden />
          {STEPS[progress.step] ?? "Working"}
        </p>
        {progress.tools.map((tool) => (
          <p key={tool.name} className="text-muted flex items-center gap-2">
            {tool.status === "running" ? (
              <LoaderCircle className="size-4 animate-spin" aria-hidden />
            ) : tool.status === "success" ? (
              <Check className="text-good size-4" aria-hidden />
            ) : (
              <X className="text-bad size-4" aria-hidden />
            )}
            {toolLabel(tool.name)}
          </p>
        ))}
      </div>
    </li>
  );
}
