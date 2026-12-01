import { ChevronDown, ChevronLeft, ChevronUp, Languages, Lightbulb, Search, X } from "lucide-react";
import { type FormEvent, Fragment, type ReactNode, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { api } from "../api/client";
import { useDocument, usePages, useRefreshUsage } from "../api/hooks";
import { RichText } from "../components/RichText";
import { Badge, Button, Card, ErrorNote, Spinner, inputClass } from "../components/ui";
import { escapeRegExp } from "../lib/format";

const MAX_EXPLAIN_CHARS = 4000;

/** Whitespace-tolerant, case-insensitive search (PDF text often has odd line breaks). */
function buildPattern(query: string): RegExp | null {
  const q = query.trim();
  if (q.length < 2) return null;
  return new RegExp(q.split(/\s+/).map(escapeRegExp).join("\\s+"), "gi");
}

export function DocumentReaderPage() {
  const { caseId = "", documentId = "" } = useParams();
  const [params] = useSearchParams();
  const { data: doc } = useDocument(documentId);
  const { data, isLoading, error } = usePages(documentId);
  const pages = useMemo(() => data?.pages ?? [], [data]);

  const [query, setQuery] = useState(params.get("q") ?? "");
  const [activeQuery, setActiveQuery] = useState(params.get("q") ?? "");
  const [activeHit, setActiveHit] = useState(0);
  const pattern = useMemo(() => buildPattern(activeQuery), [activeQuery]);

  // Hit counts per page, so every <mark> gets a stable global index.
  const { offsets, total } = useMemo(() => {
    const offs: number[] = [];
    let count = 0;
    for (const page of pages) {
      offs.push(count);
      if (pattern) count += page.match(pattern)?.length ?? 0;
    }
    return { offsets: offs, total: count };
  }, [pages, pattern]);

  // When arriving from a source link, jump to the first hit on (or after) the cited page.
  const initialPage = Number(params.get("page") ?? 0);
  const startedRef = useRef(false);
  useEffect(() => {
    if (startedRef.current || !pages.length) return;
    startedRef.current = true;
    if (initialPage > 0 && pattern) {
      const idx = offsets[initialPage - 1] ?? 0;
      setActiveHit(idx < total ? idx : 0);
    }
    if (initialPage > 0 && (!pattern || total === 0)) {
      document.getElementById(`page-${initialPage}`)?.scrollIntoView({ block: "start" });
    }
  }, [pages.length, initialPage, pattern, offsets, total]);

  useEffect(() => {
    if (!pattern || total === 0) return;
    document.querySelector(`[data-hit="${activeHit}"]`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [activeHit, pattern, total]);

  const submitSearch = (e: FormEvent) => {
    e.preventDefault();
    setActiveQuery(query);
    setActiveHit(0);
  };
  const step = (delta: number) => total && setActiveHit((h) => (h + delta + total) % total);

  const renderPage = (text: string, pageIndex: number): ReactNode => {
    if (!pattern) return text;
    let hit = offsets[pageIndex] ?? 0;
    const parts: ReactNode[] = [];
    let last = 0;
    for (const match of text.matchAll(pattern)) {
      const start = match.index ?? 0;
      parts.push(text.slice(last, start));
      const index = hit++;
      parts.push(
        <mark key={start} data-hit={index} className={index === activeHit ? "hit hit-active" : "hit"}>
          {match[0]}
        </mark>,
      );
      last = start + match[0].length;
    }
    parts.push(text.slice(last));
    return parts.map((p, i) => <Fragment key={i}>{p}</Fragment>);
  };

  // ----- Select text → Explain -----
  const readerRef = useRef<HTMLDivElement>(null);
  const [selection, setSelection] = useState<{ text: string; x: number; y: number } | null>(null);
  const [explain, setExplain] = useState<{ text: string; result?: string; error?: unknown } | null>(null);
  const refreshUsage = useRefreshUsage();

  const captureSelection = useCallback(() => {
    const sel = window.getSelection();
    const text = sel?.toString().trim() ?? "";
    if (!sel || sel.rangeCount === 0 || text.length < 3 || !readerRef.current?.contains(sel.anchorNode)) {
      setSelection(null);
      return;
    }
    const rect = sel.getRangeAt(0).getBoundingClientRect();
    setSelection({
      text: text.slice(0, MAX_EXPLAIN_CHARS),
      x: Math.min(Math.max(rect.left + rect.width / 2, 70), window.innerWidth - 70),
      y: Math.min(rect.bottom + 10, window.innerHeight - 56),
    });
  }, []);

  useEffect(() => {
    const clear = () => setSelection(null);
    const onSelectionChange = () => {
      if (!window.getSelection()?.toString().trim()) clear();
    };
    document.addEventListener("selectionchange", onSelectionChange);
    window.addEventListener("scroll", clear, { passive: true });
    return () => {
      document.removeEventListener("selectionchange", onSelectionChange);
      window.removeEventListener("scroll", clear);
    };
  }, []);

  const runExplain = async () => {
    if (!selection) return;
    const text = selection.text;
    setSelection(null);
    window.getSelection()?.removeAllRanges();
    setExplain({ text });
    try {
      const { explanation } = await api.explain(text);
      setExplain({ text, result: explanation });
      refreshUsage();
    } catch (err) {
      setExplain({ text, error: err });
    }
  };

  // ----- Translation -----
  const [translations, setTranslations] = useState<Record<number, string | "loading">>({});
  const [translateError, setTranslateError] = useState<unknown>(null);
  const translate = async (page: number) => {
    setTranslateError(null);
    setTranslations((t) => ({ ...t, [page]: "loading" }));
    try {
      const { text } = await api.translatePage(documentId, page);
      setTranslations((t) => ({ ...t, [page]: text }));
      refreshUsage();
    } catch (err) {
      setTranslateError(err);
      setTranslations(({ [page]: _, ...rest }) => rest);
    }
  };
  const offerTranslation = doc ? doc.language !== "eng" : false;

  if (isLoading) return <Spinner />;
  if (error) return <ErrorNote error={error} />;

  return (
    <div>
      <Link to={`/cases/${caseId}?tab=insights&doc=${documentId}`} className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-ink-900">
        <ChevronLeft className="size-4" aria-hidden /> Back to case
      </Link>

      <div className="sticky top-14 z-20 -mx-4 mb-4 border-b border-slate-200 bg-paper/95 px-4 py-3 backdrop-blur">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="min-w-0 flex-1 truncate font-serif text-xl font-semibold text-ink-900" title={doc?.filename}>
            {doc?.filename}
          </h1>
          <form onSubmit={submitSearch} className="flex items-center gap-1">
            <div className="relative">
              <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-slate-400" aria-hidden />
              <input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search in document"
                className={`${inputClass} w-56 pl-9`}
                aria-label="Search in document"
              />
            </div>
            {pattern && (
              <>
                <span className="min-w-16 text-center text-xs text-slate-500" aria-live="polite">
                  {total ? `${activeHit + 1} / ${total}` : "No matches"}
                </span>
                <Button type="button" variant="ghost" size="sm" onClick={() => step(-1)} aria-label="Previous match">
                  <ChevronUp className="size-4" />
                </Button>
                <Button type="button" variant="ghost" size="sm" onClick={() => step(1)} aria-label="Next match">
                  <ChevronDown className="size-4" />
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() => {
                    setQuery("");
                    setActiveQuery("");
                  }}
                  aria-label="Clear search"
                >
                  <X className="size-4" />
                </Button>
              </>
            )}
          </form>
        </div>
        <p className="mt-1 text-xs text-slate-500">Tip: select any passage to get a plain-English explanation.</p>
      </div>

      <ErrorNote error={translateError} className="mb-4" />

      <div ref={readerRef} onMouseUp={captureSelection} onTouchEnd={() => setTimeout(captureSelection, 50)} className="space-y-6">
        {pages.map((text, i) => {
          const pageNo = i + 1;
          const translation = translations[pageNo];
          return (
            <Card key={pageNo} className="scroll-mt-36 p-5 sm:p-8">
              <div id={`page-${pageNo}`} className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-2">
                <span className="text-xs font-semibold tracking-wider text-slate-400 uppercase">
                  Page {pageNo} of {pages.length}
                </span>
                <span className="flex items-center gap-2">
                  {data?.ocr_pages.includes(pageNo) && <Badge tone="amber">OCR — verify against original</Badge>}
                  {(offerTranslation || data?.ocr_pages.includes(pageNo)) && !translation && text.trim() && (
                    <Button variant="ghost" size="sm" icon={<Languages className="size-4" />} onClick={() => translate(pageNo)}>
                      Translate to English
                    </Button>
                  )}
                </span>
              </div>
              {translation && (
                <div className="mb-4 rounded-lg bg-ink-50 p-4 text-sm">
                  <p className="mb-2 text-xs font-semibold tracking-wider text-ink-700 uppercase">English translation (AI)</p>
                  {translation === "loading" ? <Spinner label="Translating…" /> : <p className="whitespace-pre-wrap">{translation}</p>}
                </div>
              )}
              <div className="font-serif text-[15px] leading-7 break-words whitespace-pre-wrap text-slate-800">
                {text.trim() ? renderPage(text, i) : <span className="text-slate-400 italic">No text on this page.</span>}
              </div>
            </Card>
          );
        })}
      </div>

      {selection && (
        <button
          onMouseDown={(e) => e.preventDefault()}
          onClick={runExplain}
          style={{ left: selection.x, top: selection.y }}
          className="fixed z-40 inline-flex -translate-x-1/2 items-center gap-1.5 rounded-full bg-ink-900 px-3 py-1.5 text-sm font-medium text-white shadow-lg hover:bg-ink-800"
        >
          <Lightbulb className="size-4 text-brass-400" aria-hidden /> Explain
        </button>
      )}

      {explain && (
        <aside
          className="fixed inset-x-0 bottom-0 z-40 max-h-[70vh] overflow-y-auto rounded-t-2xl border border-slate-200 bg-white p-5 shadow-2xl sm:inset-x-auto sm:top-20 sm:right-4 sm:bottom-4 sm:max-h-none sm:w-96 sm:rounded-2xl"
          aria-label="Explanation"
        >
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 font-semibold text-ink-900">
              <Lightbulb className="size-4 text-brass-500" aria-hidden /> Explanation
            </h2>
            <button onClick={() => setExplain(null)} className="rounded p-1 text-slate-500 hover:bg-slate-100" aria-label="Close explanation">
              <X className="size-4" />
            </button>
          </div>
          <blockquote className="mb-4 line-clamp-6 border-l-2 border-brass-400 pl-3 text-sm text-slate-500 italic">{explain.text}</blockquote>
          {explain.result ? (
            <div className="text-sm">
              <RichText text={explain.result} />
            </div>
          ) : explain.error ? (
            <ErrorNote error={explain.error} />
          ) : (
            <Spinner label="Explaining…" />
          )}
        </aside>
      )}
    </div>
  );
}
