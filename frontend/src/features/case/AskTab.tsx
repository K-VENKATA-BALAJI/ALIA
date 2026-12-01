import { useQueryClient } from "@tanstack/react-query";
import { MessageSquareQuote, SendHorizontal, Trash2 } from "lucide-react";
import { type FormEvent, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { api } from "../../api/client";
import { keys, useMessages, useRefreshUsage } from "../../api/hooks";
import type { Message, Source } from "../../api/types";
import { RichText } from "../../components/RichText";
import { Button, EmptyState, ErrorNote, Spinner, cx, inputClass } from "../../components/ui";

const SUGGESTIONS = [
  "What are the main allegations against the accused?",
  "Which documents mention the date of arrest?",
  "What are the contradictions between the witness statements?",
  "Summarise the grounds for bail available on this record.",
];

export function AskTab({ caseId, hasDocuments }: { caseId: string; hasDocuments: boolean }) {
  const { data: messages, isLoading } = useMessages(caseId);
  const qc = useQueryClient();
  const refreshUsage = useRefreshUsage();
  const navigate = useNavigate();
  const [question, setQuestion] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [error, setError] = useState<unknown>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }), [messages, pendingQuestion]);

  const openSource = (s: Source) =>
    navigate(`/cases/${caseId}/documents/${s.document_id}?page=${s.page}&q=${encodeURIComponent(s.excerpt.slice(0, 60))}`);

  const ask = async (text: string) => {
    const q = text.trim();
    if (q.length < 2 || pendingQuestion) return;
    setPendingQuestion(q);
    setQuestion("");
    setError(null);
    try {
      const pair = await api.ask(caseId, q);
      qc.setQueryData<Message[]>(keys.messages(caseId), (old) => [...(old ?? []), ...pair]);
      refreshUsage();
    } catch (err) {
      setError(err);
      setQuestion(q);
    } finally {
      setPendingQuestion(null);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(question);
  };

  const clear = async () => {
    if (!window.confirm("Clear this conversation?")) return;
    await api.clearMessages(caseId);
    qc.setQueryData(keys.messages(caseId), []);
  };

  if (isLoading) return <Spinner />;

  return (
    <div className="flex flex-col">
      {messages && messages.length > 0 ? (
        <div className="mb-2 flex justify-end">
          <Button variant="ghost" size="sm" icon={<Trash2 className="size-4" />} onClick={clear}>
            Clear
          </Button>
        </div>
      ) : (
        <EmptyState icon={<MessageSquareQuote className="size-6" />} title="Ask anything about this case file">
          Answers come only from your documents, with page references you can click to verify.
          {hasDocuments && (
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => ask(s)}
                  className="rounded-full border border-slate-300 bg-white px-3 py-1 text-xs text-slate-600 hover:border-ink-600 hover:text-ink-900"
                >
                  {s}
                </button>
              ))}
            </div>
          )}
        </EmptyState>
      )}

      <div className="space-y-4">
        {messages?.map((m) => <Bubble key={m.id} message={m} onSource={openSource} />)}
        {pendingQuestion && (
          <>
            <Bubble message={{ id: "pending", role: "user", content: pendingQuestion, sources: [], created_at: "" }} onSource={openSource} />
            <div className="flex items-center gap-2 text-sm text-slate-500">
              <span className="flex gap-1">
                <span className="size-2 animate-bounce rounded-full bg-ink-600 [animation-delay:-0.3s]" />
                <span className="size-2 animate-bounce rounded-full bg-ink-600 [animation-delay:-0.15s]" />
                <span className="size-2 animate-bounce rounded-full bg-ink-600" />
              </span>
              Reading the case file…
            </div>
          </>
        )}
        <div ref={bottomRef} />
      </div>

      <ErrorNote error={error} className="mt-4" />
      <form onSubmit={onSubmit} className="sticky bottom-0 mt-4 flex gap-2 bg-white pt-2 pb-1">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={hasDocuments ? "Ask a question about this case…" : "Upload a document to start asking questions"}
          disabled={!hasDocuments}
          maxLength={2000}
          className={inputClass}
          aria-label="Your question"
        />
        <Button type="submit" disabled={!hasDocuments || question.trim().length < 2} loading={Boolean(pendingQuestion)} aria-label="Ask">
          <SendHorizontal className="size-4" />
        </Button>
      </form>
    </div>
  );
}

function Bubble({ message, onSource }: { message: Message; onSource: (s: Source) => void }) {
  const mine = message.role === "user";
  return (
    <div className={cx("flex", mine ? "justify-end" : "justify-start")}>
      <div className={cx("max-w-[92%] rounded-2xl px-4 py-3 text-sm", mine ? "bg-ink-900 text-white" : "border border-slate-200 bg-slate-50")}>
        {mine ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <>
            <RichText text={message.content} sources={message.sources} onSource={onSource} />
            {message.sources.length > 0 && (
              <div className="mt-3 border-t border-slate-200 pt-2">
                <p className="mb-1 text-[11px] font-semibold tracking-wide text-slate-500 uppercase">Sources</p>
                <ul className="space-y-1">
                  {message.sources.map((s) => (
                    <li key={s.label}>
                      <button onClick={() => onSource(s)} className="text-left text-xs text-ink-700 hover:underline">
                        {s.document_name}, page {s.page}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
