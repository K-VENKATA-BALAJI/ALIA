import { Briefcase, FileText, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";

import { useCases, useCreateCase, useMe } from "../api/hooks";
import { Badge, Button, Card, EmptyState, ErrorNote, Modal, Spinner, inputClass } from "../components/ui";
import { CaseForm } from "../features/case/CaseForm";
import { relativeDate } from "../lib/format";

export function CasesPage() {
  const { data: cases, isLoading, error } = useCases();
  const { data: user } = useMe();
  const createCase = useCreateCase();
  const navigate = useNavigate();
  const [creating, setCreating] = useState(false);
  const [query, setQuery] = useState("");

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return cases ?? [];
    return (cases ?? []).filter((c) =>
      [c.title, c.court, c.case_number].some((v) => v?.toLowerCase().includes(q)),
    );
  }, [cases, query]);

  return (
    <div>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-serif text-3xl font-semibold text-ink-900">Your cases</h1>
          {user && (
            <p className="mt-1 text-sm text-slate-500">
              {user.usage.documents_used} of {user.usage.documents_limit} documents used this month
            </p>
          )}
        </div>
        <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>
          New case
        </Button>
      </div>

      {(cases?.length ?? 0) > 4 && (
        <div className="relative mb-4 max-w-sm">
          <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-slate-400" aria-hidden />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search by title, court or number"
            className={`${inputClass} pl-9`}
            aria-label="Search cases"
          />
        </div>
      )}

      <ErrorNote error={error} />
      {isLoading ? (
        <Spinner />
      ) : cases?.length === 0 ? (
        <Card>
          <EmptyState icon={<Briefcase className="size-6" />} title="No cases yet">
            Create a case, upload the FIR, charge-sheet, plaint or judgments, and ALIA will prepare the list of dates,
            synopsis and a breakdown of every document.
            <div className="mt-4">
              <Button icon={<Plus className="size-4" />} onClick={() => setCreating(true)}>
                Create your first case
              </Button>
            </div>
          </EmptyState>
        </Card>
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((c) => (
            <li key={c.id}>
              <Link
                to={`/cases/${c.id}`}
                className="block h-full rounded-xl border border-slate-200 bg-white p-5 shadow-sm transition hover:border-ink-600/40 hover:shadow-md"
              >
                <div className="mb-2 flex items-center gap-2">
                  <Badge tone={c.case_type === "criminal" ? "red" : "ink"}>{c.case_type === "criminal" ? "Criminal" : "Civil"}</Badge>
                  {c.acting_for && <Badge>For {c.acting_for}</Badge>}
                </div>
                <h2 className="line-clamp-2 font-serif text-lg font-semibold text-ink-900">{c.title}</h2>
                <p className="mt-1 truncate text-sm text-slate-500">
                  {[c.court, c.case_number].filter(Boolean).join(" · ") || "No court details"}
                </p>
                <div className="mt-4 flex items-center justify-between text-xs text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <FileText className="size-3.5" aria-hidden /> {c.document_count} document{c.document_count === 1 ? "" : "s"}
                  </span>
                  <span>Updated {relativeDate(c.updated_at)}</span>
                </div>
              </Link>
            </li>
          ))}
        </ul>
      )}

      {creating && (
        <Modal title="New case" onClose={() => setCreating(false)}>
          <CaseForm
            submitLabel="Create case"
            onSubmit={async (data) => {
              const created = await createCase.mutateAsync(data);
              navigate(`/cases/${created.id}`);
            }}
          />
        </Modal>
      )}
    </div>
  );
}
