import { useQueryClient } from "@tanstack/react-query";
import { CalendarClock, ChevronLeft, FileSearch, MessageSquareQuote, Pencil, Shuffle, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { api } from "../api/client";
import { keys, useCase } from "../api/hooks";
import { Badge, Button, Card, ErrorNote, Modal, Spinner, cx } from "../components/ui";
import { AskTab } from "../features/case/AskTab";
import { BriefTab } from "../features/case/BriefTab";
import { CaseForm } from "../features/case/CaseForm";
import { DocumentsPanel } from "../features/case/DocumentsPanel";
import { InsightsTab } from "../features/case/InsightsTab";
import { LawsTab } from "../features/case/LawsTab";

const TABS = [
  { id: "brief", label: "Dates & Synopsis", icon: CalendarClock },
  { id: "insights", label: "Document breakdown", icon: FileSearch },
  { id: "ask", label: "Ask", icon: MessageSquareQuote },
  { id: "laws", label: "IPC → BNS", icon: Shuffle },
] as const;
type TabId = (typeof TABS)[number]["id"];

export function CaseWorkspacePage() {
  const { caseId = "" } = useParams();
  const { data: caseData, isLoading, error } = useCase(caseId);
  const [params, setParams] = useSearchParams();
  const [editing, setEditing] = useState(false);
  const qc = useQueryClient();
  const navigate = useNavigate();

  const tab = (TABS.find((t) => t.id === params.get("tab"))?.id ?? "brief") as TabId;
  const selectedDoc = params.get("doc") ?? caseData?.documents.find((d) => d.status === "ready")?.id;

  const update = (next: Record<string, string>) => setParams({ ...Object.fromEntries(params), ...next }, { replace: true });

  if (isLoading) return <Spinner />;
  if (error || !caseData) return <ErrorNote error={error ?? "Case not found."} />;

  const remove = async () => {
    if (!window.confirm(`Delete "${caseData.title}" with all its documents and chat? This cannot be undone.`)) return;
    await api.deleteCase(caseData.id);
    qc.invalidateQueries({ queryKey: keys.cases });
    navigate("/");
  };

  const hasReadyDocs = caseData.documents.some((d) => d.status === "ready");

  return (
    <div>
      <Link to="/" className="mb-3 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-ink-900">
        <ChevronLeft className="size-4" aria-hidden /> All cases
      </Link>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="mb-1 flex flex-wrap gap-2">
            <Badge tone={caseData.case_type === "criminal" ? "red" : "ink"}>
              {caseData.case_type === "criminal" ? "Criminal" : "Civil"}
            </Badge>
            {caseData.acting_for && <Badge>For {caseData.acting_for}</Badge>}
          </div>
          <h1 className="font-serif text-2xl font-semibold text-ink-900 sm:text-3xl">{caseData.title}</h1>
          <p className="text-sm text-slate-500">{[caseData.court, caseData.case_number].filter(Boolean).join(" · ")}</p>
        </div>
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" icon={<Pencil className="size-4" />} onClick={() => setEditing(true)}>
            Edit
          </Button>
          <Button variant="ghost" size="sm" icon={<Trash2 className="size-4" />} onClick={remove} aria-label="Delete case" />
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <aside className="lg:sticky lg:top-20 lg:self-start">
          <DocumentsPanel
            caseData={caseData}
            selectedId={selectedDoc}
            onSelect={(id) => update({ doc: id, tab: "insights" })}
          />
        </aside>

        <Card className="min-w-0">
          <div className="flex overflow-x-auto border-b border-slate-200" role="tablist">
            {TABS.map(({ id, label, icon: Icon }) => (
              <button
                key={id}
                role="tab"
                aria-selected={tab === id}
                onClick={() => update({ tab: id })}
                className={cx(
                  "flex shrink-0 items-center gap-2 border-b-2 px-4 py-3 text-sm font-medium",
                  tab === id ? "border-brass-500 text-ink-900" : "border-transparent text-slate-500 hover:text-slate-800",
                )}
              >
                <Icon className="size-4" aria-hidden /> {label}
              </button>
            ))}
          </div>
          <div className="p-4 sm:p-6">
            {tab === "brief" && <BriefTab caseData={caseData} />}
            {tab === "insights" && <InsightsTab caseId={caseData.id} documentId={selectedDoc} />}
            {tab === "ask" && <AskTab caseId={caseData.id} hasDocuments={hasReadyDocs} />}
            {tab === "laws" && <LawsTab caseId={caseData.id} />}
          </div>
        </Card>
      </div>

      {editing && (
        <Modal title="Edit case" onClose={() => setEditing(false)}>
          <CaseForm
            initial={caseData}
            submitLabel="Save changes"
            onSubmit={async (data) => {
              qc.setQueryData(keys.case(caseData.id), await api.updateCase(caseData.id, data));
              qc.invalidateQueries({ queryKey: keys.cases });
              setEditing(false);
            }}
          />
        </Modal>
      )}
    </div>
  );
}
