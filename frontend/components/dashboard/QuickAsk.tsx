"use client";

import { ArrowRight } from "lucide-react";
import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { handOffQuestion, SUGGESTIONS } from "@/lib/suggestions";

export function QuickAsk() {
  const router = useRouter();
  const [text, setText] = useState("");

  function ask(question: string) {
    if (!question.trim()) return;
    handOffQuestion(question);
    router.push("/assistant");
  }

  return (
    <section className="from-navy-900 to-navy-700 rounded-xl bg-linear-to-r p-6 text-white">
      <h2 className="text-lg font-semibold">What can I help you with?</h2>
      <form
        className="bg-surface mt-4 flex items-center rounded-lg p-1.5"
        onSubmit={(e: FormEvent) => {
          e.preventDefault();
          ask(text);
        }}
      >
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          maxLength={2000}
          aria-label="Ask the AI assistant"
          placeholder="Ask about a policy, your leave or an IT problem"
          className="text-ink placeholder:text-muted min-h-10 min-w-0 flex-1 bg-transparent px-3 text-base outline-none sm:text-sm"
        />
        <button
          type="submit"
          aria-label="Ask"
          className="bg-accent hover:bg-accent-strong grid size-10 place-items-center rounded-md transition-colors"
        >
          <ArrowRight className="size-5" />
        </button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {SUGGESTIONS.slice(0, 3).map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => ask(s)}
            className="border-navy-300/40 text-navy-100 rounded-full border px-3 py-1.5 text-left text-xs transition-colors hover:bg-white/10"
          >
            {s}
          </button>
        ))}
      </div>
    </section>
  );
}
