import { Fragment, type ReactNode } from "react";

import type { Source } from "../api/types";

/**
 * Renders AI output safely (no innerHTML): paragraphs, "- " bullet lists, **bold**,
 * and [S1]-style source markers as clickable chips.
 */
export function RichText({ text, sources, onSource }: { text: string; sources?: Source[]; onSource?: (s: Source) => void }) {
  const byLabel = new Map((sources ?? []).map((s) => [s.label, s]));

  const inline = (line: string, key: string): ReactNode[] =>
    line.split(/(\*\*[^*]+\*\*|\[S\d+\])/g).map((part, i) => {
      const k = `${key}-${i}`;
      if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={k}>{part.slice(2, -2)}</strong>;
      const marker = /^\[(S\d+)\]$/.exec(part);
      if (marker) {
        const source = byLabel.get(marker[1]!);
        if (!source) return null;
        return (
          <button
            key={k}
            type="button"
            onClick={() => onSource?.(source)}
            title={`${source.document_name}, page ${source.page}`}
            className="mx-0.5 inline-flex -translate-y-px items-center rounded bg-ink-100 px-1.5 text-[11px] font-semibold text-ink-800 hover:bg-ink-600 hover:text-white"
          >
            p.{source.page}
          </button>
        );
      }
      return <Fragment key={k}>{part}</Fragment>;
    });

  const blocks = text.trim().split(/\n{2,}/);
  return (
    <div className="space-y-3 leading-relaxed">
      {blocks.map((block, b) => {
        const lines = block.split("\n");
        if (lines.every((l) => /^\s*[-*•]\s+/.test(l))) {
          return (
            <ul key={b} className="list-disc space-y-1 pl-5">
              {lines.map((l, i) => (
                <li key={i}>{inline(l.replace(/^\s*[-*•]\s+/, ""), `${b}-${i}`)}</li>
              ))}
            </ul>
          );
        }
        return (
          <p key={b}>
            {lines.map((l, i) => (
              <Fragment key={i}>
                {i > 0 && <br />}
                {inline(l, `${b}-${i}`)}
              </Fragment>
            ))}
          </p>
        );
      })}
    </div>
  );
}
