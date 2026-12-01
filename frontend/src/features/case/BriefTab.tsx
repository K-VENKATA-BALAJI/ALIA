import { useQueryClient } from "@tanstack/react-query";
import { CalendarClock, Download, RefreshCw, Sparkles } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { api } from "../../api/client";
import { keys, useRefreshUsage } from "../../api/hooks";
import type { CaseDetail } from "../../api/types";
import { Button, EmptyState, ErrorNote } from "../../components/ui";
import { courtDate, relativeDate } from "../../lib/format";

export function BriefTab({ caseData }: { caseData: CaseDetail }) {
  const qc = useQueryClient();
  const refreshUsage = useRefreshUsage();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const brief = caseData.brief;
  const readyCount = caseData.documents.filter((d) => d.status === "ready").length;

  const generate = async () => {
    setPending(true);
    setError(null);
    try {
      qc.setQueryData(keys.case(caseData.id), await api.generateBrief(caseData.id));
      refreshUsage();
    } catch (err) {
      setError(err);
    } finally {
      setPending(false);
    }
  };

  if (!brief) {
    return (
      <EmptyState icon={<CalendarClock className="size-6" />} title="List of Dates & Synopsis">
        ALIA reads every document in this case and drafts a chronological list of dates and a synopsis
        {caseData.acting_for ? ` from the ${caseData.acting_for}'s side` : ""}.
        <div className="mt-4 flex flex-col items-center gap-3">
          <Button icon={<Sparkles className="size-4" />} loading={pending} disabled={readyCount === 0} onClick={generate}>
            {pending ? "Drafting…" : "Prepare brief"}
          </Button>
          {readyCount === 0 && <span className="text-xs">Upload at least one document first.</span>}
          <ErrorNote error={error} />
        </div>
      </EmptyState>
    );
  }

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-slate-500">
          Drafted {caseData.brief_generated_at ? relativeDate(caseData.brief_generated_at) : ""} from {readyCount} document
          {readyCount === 1 ? "" : "s"}. Verify against the record before filing.
        </p>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" icon={<RefreshCw className="size-4" />} loading={pending} onClick={generate}>
            Regenerate
          </Button>
          <a
            href={api.briefDocxUrl(caseData.id)}
            className="inline-flex items-center gap-2 rounded-lg bg-ink-900 px-2.5 py-1.5 text-sm font-medium text-white hover:bg-ink-800"
          >
            <Download className="size-4" aria-hidden /> Word
          </a>
        </div>
      </div>
      <ErrorNote error={error} />

      <section>
        <h3 className="mb-3 font-serif text-xl font-semibold text-ink-900">List of Dates & Events</h3>
        <div className="overflow-x-auto rounded-lg border border-slate-200">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs tracking-wide text-slate-500 uppercase">
              <tr>
                <th className="w-32 px-3 py-2">Date</th>
                <th className="px-3 py-2">Particulars</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {brief.list_of_dates.map((item, i) => (
                <tr key={i} className="align-top">
                  <td className="px-3 py-2 font-medium whitespace-nowrap text-ink-900">{courtDate(item.date)}</td>
                  <td className="px-3 py-2">
                    {item.event}
                    {item.document_id && (
                      <Link
                        to={`/cases/${caseData.id}/documents/${item.document_id}`}
                        className="ml-2 text-xs text-ink-600 hover:underline"
                      >
                        {item.document_name}
                      </Link>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section>
        <h3 className="mb-3 font-serif text-xl font-semibold text-ink-900">Synopsis</h3>
        <div className="space-y-3 text-justify leading-relaxed">
          {brief.synopsis.split(/\n{2,}/).map((p, i) => (
            <p key={i}>{p}</p>
          ))}
        </div>
      </section>

      {brief.issues.length > 0 && (
        <section>
          <h3 className="mb-3 font-serif text-xl font-semibold text-ink-900">Points for consideration</h3>
          <ol className="list-decimal space-y-1 pl-5">
            {brief.issues.map((issue, i) => (
              <li key={i}>{issue}</li>
            ))}
          </ol>
        </section>
      )}

      {brief.gaps.length > 0 && (
        <section className="rounded-lg bg-brass-100 p-4">
          <h3 className="mb-2 font-semibold text-brass-600">To verify / missing from the file</h3>
          <ul className="list-disc space-y-1 pl-5 text-sm">
            {brief.gaps.map((gap, i) => (
              <li key={i}>{gap}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
