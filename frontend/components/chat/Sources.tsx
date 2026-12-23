import { ChevronDown, FileText } from "lucide-react";
import { formatDate } from "@/lib/format";
import type { Citation } from "@/types/api";

export function Sources({
  citations,
  open,
  active,
  onToggle,
}: {
  citations: Citation[];
  open: boolean;
  active: number | null;
  onToggle: (open: boolean) => void;
}) {
  return (
    <div className="border-line mt-4 rounded-lg border">
      <button
        type="button"
        aria-expanded={open}
        onClick={() => onToggle(!open)}
        className="flex min-h-10 w-full items-center gap-2 px-3 text-sm font-medium"
      >
        <FileText className="text-accent size-4" aria-hidden />
        {citations.length === 1 ? "1 source" : `${citations.length} sources`}
        <ChevronDown
          className={`text-muted ml-auto size-4 transition-transform ${open ? "rotate-180" : ""}`}
          aria-hidden
        />
      </button>
      {open && (
        <ol className="border-line divide-line divide-y border-t">
          {citations.map((c) => (
            <li
              key={c.number}
              className={`p-3 text-sm transition-colors ${active === c.number ? "bg-accent-soft" : ""}`}
            >
              <p className="font-medium">
                {c.number}. {c.title}
              </p>
              <p className="text-muted">
                {[
                  c.section && `Section ${c.section}`,
                  c.page && `Page ${c.page}`,
                  `Version ${c.version}`,
                  `Effective ${formatDate(c.effective_date)}`,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              <blockquote className="border-line text-muted mt-2 border-l-2 pl-3">
                {c.excerpt}
              </blockquote>
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
