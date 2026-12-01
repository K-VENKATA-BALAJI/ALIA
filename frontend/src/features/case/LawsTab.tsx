import { ArrowRight, Search, Shuffle } from "lucide-react";
import { type FormEvent, useState } from "react";
import { Link } from "react-router";

import { api } from "../../api/client";
import { useCaseLaws } from "../../api/hooks";
import type { LawMapping } from "../../api/types";
import { Badge, Button, ErrorNote, Spinner, inputClass } from "../../components/ui";

const NEW_NAME: Record<string, string> = { IPC: "BNS", CrPC: "BNSS", IEA: "BSA" };

function MappingRow({ mapping }: { mapping: LawMapping }) {
  return (
    <div>
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold text-slate-700">
          S. {mapping.old_section} {mapping.old_code}
        </span>
        <ArrowRight className="size-4 text-slate-400" aria-hidden />
        {mapping.new_section ? (
          <span className="font-semibold text-ink-800">
            S. {mapping.new_section} {mapping.new_code}
          </span>
        ) : (
          <Badge tone="amber">No direct equivalent</Badge>
        )}
      </div>
      <p className="text-sm text-slate-600">{mapping.subject}</p>
      {mapping.note && <p className="mt-1 text-xs text-brass-600">{mapping.note}</p>}
    </div>
  );
}

export function LawsTab({ caseId }: { caseId: string }) {
  const { data: refs, isLoading, error } = useCaseLaws(caseId);

  return (
    <div className="space-y-8">
      <LawLookup />

      <section>
        <h3 className="mb-1 font-serif text-xl font-semibold text-ink-900">Old-law references in this case</h3>
        <p className="mb-3 text-sm text-slate-500">
          IPC, CrPC and Evidence Act provisions found in your documents, with their BNS / BNSS / BSA equivalents.
        </p>
        {isLoading ? (
          <Spinner />
        ) : error ? (
          <ErrorNote error={error} />
        ) : !refs?.length ? (
          <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">No IPC / CrPC / Evidence Act references found yet.</p>
        ) : (
          <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
            {refs.map((ref) => (
              <li key={`${ref.old_code}-${ref.old_section}`} className="flex flex-wrap items-start justify-between gap-3 p-3">
                {ref.mapping ? (
                  <MappingRow mapping={{ ...ref.mapping, old_section: ref.old_section }} />
                ) : (
                  <div>
                    <span className="font-semibold text-slate-700">
                      S. {ref.old_section} {ref.old_code}
                    </span>
                    <p className="text-sm text-slate-500">
                      Not in ALIA's verified table yet — check the official {ref.old_code}→{NEW_NAME[ref.old_code]} correspondence table.
                    </p>
                  </div>
                )}
                <div className="flex flex-wrap gap-1">
                  {ref.occurrences.slice(0, 4).map((o, i) => (
                    <Link
                      key={i}
                      to={`/cases/${caseId}/documents/${o.document_id}?page=${o.page}&q=${encodeURIComponent(ref.old_section)}`}
                      className="rounded bg-slate-100 px-1.5 py-0.5 text-xs text-slate-600 hover:bg-ink-100"
                      title={o.document_name}
                    >
                      {o.document_name.slice(0, 18)} p.{o.page}
                    </Link>
                  ))}
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function LawLookup() {
  const [code, setCode] = useState("IPC");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<LawMapping[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) return;
    setPending(true);
    setError(null);
    try {
      // A section number (e.g. 302, 498A, 156(3)) is looked up exactly; words search by subject.
      if (/^\d+[A-Za-z]*(\(\d+\))?$/.test(q)) setResults([await api.lawLookup(code, q)]);
      else setResults((await api.lawSearch(q)).filter((m) => m.old_code === code));
    } catch (err) {
      setResults(null);
      setError(err);
    } finally {
      setPending(false);
    }
  };

  return (
    <section className="rounded-xl bg-ink-50 p-4">
      <h3 className="mb-3 flex items-center gap-2 font-semibold text-ink-900">
        <Shuffle className="size-4" aria-hidden /> Section converter
      </h3>
      <form onSubmit={submit} className="flex flex-wrap gap-2">
        <select value={code} onChange={(e) => setCode(e.target.value)} className={`${inputClass} w-auto`} aria-label="Old code">
          <option value="IPC">IPC → BNS</option>
          <option value="CrPC">CrPC → BNSS</option>
          <option value="IEA">Evidence Act → BSA</option>
        </select>
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Section (e.g. 420) or subject (e.g. bail)"
          className={`${inputClass} min-w-48 flex-1`}
          aria-label="Section or subject"
        />
        <Button type="submit" loading={pending} icon={<Search className="size-4" />}>
          Convert
        </Button>
      </form>
      <ErrorNote error={error} className="mt-3" />
      {results && (
        <div className="mt-3 space-y-3 rounded-lg bg-white p-3">
          {results.length ? results.map((m) => <MappingRow key={m.old_section} mapping={m} />) : <p className="text-sm text-slate-500">No matches.</p>}
        </div>
      )}
    </section>
  );
}
