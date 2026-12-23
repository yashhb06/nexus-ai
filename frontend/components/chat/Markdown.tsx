import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

/** Renders an answer. Raw HTML is not interpreted, and images are dropped. */
export function Markdown({
  text,
  onCite,
}: {
  text: string;
  onCite: (number: number) => void;
}) {
  // [1] becomes a link that opens the matching source.
  const linked = text.replace(/\[(\d{1,2})\](?!\()/g, "[$1](#source-$1)");
  return (
    <div className="answer text-[15px] leading-relaxed">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        disallowedElements={["img"]}
        components={{
          a({ href, children }) {
            const source = href?.match(/^#source-(\d+)$/)?.[1];
            if (source) {
              return (
                <button
                  type="button"
                  onClick={() => onCite(Number(source))}
                  aria-label={`Show source ${source}`}
                  className="bg-accent-soft text-accent-strong hover:bg-accent mx-0.5 inline-grid h-5 min-w-5 place-items-center rounded px-1 align-text-top text-xs font-semibold transition-colors hover:text-white"
                >
                  {children}
                </button>
              );
            }
            return (
              <a href={href} target="_blank" rel="noreferrer" className="text-accent-strong underline">
                {children}
              </a>
            );
          },
        }}
      >
        {linked}
      </ReactMarkdown>
    </div>
  );
}
