import { useQueryClient } from "@tanstack/react-query";
import { BookOpen, FileSearch, RotateCw } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router";

import { api } from "../../api/client";
import { keys, useDocument } from "../../api/hooks";
import type { Insights } from "../../api/types";
import { Badge, Button, EmptyState, ErrorNote, Spinner } from "../../components/ui";
import { DOCUMENT_TYPE_LABELS, courtDate } from "../../lib/format";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h3 className="mb-2 text-xs font-semibold tracking-wider text-slate-500 uppercase">{title}</h3>
      {children}
    </section>
  );
}

function Bullets({ items }: { items: string[] }) {
  return (
    <ul className="list-disc space-y-1.5 pl-5">
      {items.map((item, i) => (
        <li key={i}>{item}</li>
      ))}
    </ul>
  );
}

export function InsightsTab({ caseId, documentId }: { caseId: string; documentId: string | undefined }) {
  const { data: doc, isLoading, error } = useDocument(documentId);
  const qc = useQueryClient();

  if (!documentId) {
    return (
      <EmptyState icon={<FileSearch className="size-6" />} title="Select a document">
        Pick a document on the left to see its breakdown: facts, issues, arguments, decision, ratio and statutes.
      </EmptyState>
    );
  }
  if (isLoading) return <Spinner />;
  if (error) return <ErrorNote error={error} />;
  if (!doc) return null;
  if (doc.status === "processing") return <Spinner label="Reading and analysing this document…" />;
  if (doc.status === "failed") return <ErrorNote error={doc.error} />;

  const analysis = doc.analysis;
  const ins: Insights | null | undefined = analysis?.insights;

  const retry = async () => {
    await api.reanalyse(doc.id);
    qc.invalidateQueries({ queryKey: keys.document(doc.id) });
    qc.invalidateQueries({ queryKey: keys.case(caseId) });
  };

  return (
    <div className="space-y-7">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="mb-1 flex flex-wrap gap-2">
            <Badge tone="ink">{DOCUMENT_TYPE_LABELS[ins?.document_type ?? "other"] ?? "Document"}</Badge>
            {ins?.date && <Badge>{courtDate(ins.date)}</Badge>}
          </div>
          <h2 className="font-serif text-2xl font-semibold text-ink-900">{ins?.title || analysis?.title_guess || doc.filename}</h2>
          <p className="text-sm text-slate-500">{[ins?.court, ins?.case_number].filter(Boolean).join(" · ")}</p>
          {ins && ins.judges.length > 0 && <p className="text-sm text-slate-500">Coram: {ins.judges.join(", ")}</p>}
        </div>
        <Link
          to={`/cases/${caseId}/documents/${doc.id}`}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-ink-900 hover:bg-slate-50"
        >
          <BookOpen className="size-4" aria-hidden /> Read full text
        </Link>
      </div>

      {analysis?.insights_error && (
        <div className="flex flex-wrap items-center gap-3">
          <ErrorNote error={`AI analysis unavailable: ${analysis.insights_error}`} />
          <Button variant="secondary" size="sm" icon={<RotateCw className="size-4" />} onClick={retry}>
            Retry
          </Button>
        </div>
      )}

      {ins && (
        <>
          {(ins.petitioners.length > 0 || ins.respondents.length > 0) && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Section title="Petitioner / Complainant side">
                <Bullets items={ins.petitioners} />
              </Section>
              <Section title="Respondent / Accused side">
                <Bullets items={ins.respondents} />
              </Section>
            </div>
          )}
          {ins.summary && (
            <Section title="Summary">
              <p className="leading-relaxed">{ins.summary}</p>
            </Section>
          )}
          {ins.decision && (
            <Section title="Decision">
              <p className="rounded-lg border-l-4 border-brass-500 bg-brass-100/60 p-3 leading-relaxed">{ins.decision}</p>
            </Section>
          )}
          {ins.facts.length > 0 && (
            <Section title="Facts">
              <Bullets items={ins.facts} />
            </Section>
          )}
          {ins.issues.length > 0 && (
            <Section title="Issues">
              <Bullets items={ins.issues} />
            </Section>
          )}
          {(ins.arguments.petitioner.length > 0 || ins.arguments.respondent.length > 0) && (
            <div className="grid gap-6 lg:grid-cols-2">
              <Section title="Petitioner's arguments">
                <Bullets items={ins.arguments.petitioner} />
              </Section>
              <Section title="Respondent's arguments">
                <Bullets items={ins.arguments.respondent} />
              </Section>
            </div>
          )}
          {ins.relief_sought.length > 0 && (
            <Section title="Relief sought">
              <Bullets items={ins.relief_sought} />
            </Section>
          )}
          {ins.ratio_decidendi.length > 0 && (
            <Section title="Ratio decidendi">
              <Bullets items={ins.ratio_decidendi} />
            </Section>
          )}
          {ins.obiter_dicta.length > 0 && (
            <Section title="Obiter dicta">
              <Bullets items={ins.obiter_dicta} />
            </Section>
          )}
          {ins.cited_cases.length > 0 && (
            <Section title="Cases cited">
              <ul className="divide-y divide-slate-100 rounded-lg border border-slate-200">
                {ins.cited_cases.map((c, i) => (
                  <li key={i} className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-sm">
                    <span>
                      <span className="font-medium italic">{c.name}</span>
                      {c.citation && <span className="text-slate-500"> — {c.citation}</span>}
                    </span>
                    {c.treatment && <Badge tone={c.treatment === "relied" ? "green" : c.treatment === "distinguished" ? "amber" : "slate"}>{c.treatment}</Badge>}
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </>
      )}

      {analysis && (analysis.statutes_detected.length > 0 || analysis.citations_detected.length > 0) && (
        <div className="grid gap-6 lg:grid-cols-2">
          {analysis.statutes_detected.length > 0 && (
            <Section title="Provisions found in text">
              <div className="flex flex-wrap gap-1.5">
                {analysis.statutes_detected.map((s) => (
                  <Badge key={`${s.code}-${s.section}`}>
                    {s.section.startsWith("Order") || s.section.startsWith("Article") ? s.section : `S. ${s.section}`} {s.code === "Constitution" ? "" : s.code}
                  </Badge>
                ))}
              </div>
            </Section>
          )}
          {analysis.citations_detected.length > 0 && (
            <Section title="Citations found in text">
              <ul className="space-y-1 text-sm">
                {analysis.citations_detected.map((c) => (
                  <li key={c.citation}>
                    <Link to={`/cases/${caseId}/documents/${doc.id}?page=${c.page}&q=${encodeURIComponent(c.citation)}`} className="text-ink-700 hover:underline">
                      {c.citation}
                    </Link>{" "}
                    <span className="text-xs text-slate-400">p.{c.page}</span>
                  </li>
                ))}
              </ul>
            </Section>
          )}
        </div>
      )}
    </div>
  );
}
