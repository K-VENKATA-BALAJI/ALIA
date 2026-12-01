import { useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, BookOpen, CheckCircle2, FileText, Loader2, RotateCw, Trash2, Upload } from "lucide-react";
import { type DragEvent, useRef, useState } from "react";
import { Link } from "react-router";

import { api } from "../../api/client";
import { keys, useMeta, useRefreshUsage } from "../../api/hooks";
import type { CaseDetail, DocumentSummary } from "../../api/types";
import { Card, ErrorNote, cx, inputClass } from "../../components/ui";
import { DOCUMENT_TYPE_LABELS } from "../../lib/format";

interface Props {
  caseData: CaseDetail;
  selectedId: string | undefined;
  onSelect: (id: string) => void;
}

export function DocumentsPanel({ caseData, selectedId, onSelect }: Props) {
  const { data: meta } = useMeta();
  const qc = useQueryClient();
  const refreshUsage = useRefreshUsage();
  const inputRef = useRef<HTMLInputElement>(null);
  const [language, setLanguage] = useState("eng");
  const [uploading, setUploading] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const [dragging, setDragging] = useState(false);

  const refresh = () => qc.invalidateQueries({ queryKey: keys.case(caseData.id) });

  const uploadFiles = async (files: FileList | File[]) => {
    setError(null);
    const list = Array.from(files);
    const maxBytes = (meta?.max_upload_mb ?? 25) * 1024 * 1024;
    for (const file of list) {
      if (!file.name.toLowerCase().endsWith(".pdf")) {
        setError(new Error(`${file.name}: only PDF files are supported.`));
        continue;
      }
      if (file.size > maxBytes) {
        setError(new Error(`${file.name}: files must be under ${meta?.max_upload_mb ?? 25} MB.`));
        continue;
      }
      setUploading((n) => n + 1);
      try {
        await api.uploadDocument(caseData.id, file, language);
      } catch (err) {
        setError(err);
      } finally {
        setUploading((n) => n - 1);
        refresh();
        refreshUsage();
      }
    }
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault();
    setDragging(false);
    if (e.dataTransfer.files.length) void uploadFiles(e.dataTransfer.files);
  };

  const remove = async (doc: DocumentSummary) => {
    if (!window.confirm(`Delete "${doc.filename}" and its analysis? This cannot be undone.`)) return;
    await api.deleteDocument(doc.id).catch(setError);
    refresh();
    qc.invalidateQueries({ queryKey: keys.caseLaws(caseData.id) });
  };

  const retry = async (doc: DocumentSummary) => {
    await api.reanalyse(doc.id).catch(setError);
    refresh();
    refreshUsage();
  };

  return (
    <Card className="p-4">
      <h2 className="mb-3 font-semibold text-slate-900">Case documents</h2>

      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={onDrop}
        className={cx(
          "rounded-lg border-2 border-dashed p-4 text-center transition-colors",
          dragging ? "border-ink-600 bg-ink-50" : "border-slate-300",
        )}
      >
        <Upload className="mx-auto size-6 text-slate-400" aria-hidden />
        <p className="mt-1 text-sm text-slate-600">
          Drop PDFs here or{" "}
          <button type="button" className="font-medium text-ink-700 hover:underline" onClick={() => inputRef.current?.click()}>
            browse
          </button>
        </p>
        <p className="text-xs text-slate-400">FIR, charge-sheet, plaint, orders, judgments… up to {meta?.max_upload_mb ?? 25} MB each</p>
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          onChange={(e) => {
            if (e.target.files) void uploadFiles(e.target.files);
            e.target.value = "";
          }}
        />
        <label className="mt-3 flex items-center justify-center gap-2 text-xs whitespace-nowrap text-slate-500">
          Language
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className={`${inputClass} w-auto py-1 text-xs`}>
            {Object.entries(meta?.languages ?? { eng: "English" }).map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </label>
      </div>

      {uploading > 0 && (
        <p className="mt-3 flex items-center gap-2 text-sm text-slate-500">
          <Loader2 className="size-4 animate-spin" aria-hidden /> Uploading {uploading} file{uploading > 1 ? "s" : ""}…
        </p>
      )}
      <ErrorNote error={error} className="mt-3" />

      <ul className="mt-4 space-y-1">
        {caseData.documents.map((doc) => (
          <li key={doc.id}>
            <div
              className={cx(
                "group flex items-start gap-2 rounded-lg p-2",
                selectedId === doc.id ? "bg-ink-50 ring-1 ring-ink-600/20" : "hover:bg-slate-50",
              )}
            >
              <button type="button" onClick={() => onSelect(doc.id)} className="flex min-w-0 flex-1 items-start gap-2 text-left">
                <StatusIcon status={doc.status} />
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-slate-800" title={doc.filename}>
                    {doc.filename}
                  </span>
                  <span className="block text-xs text-slate-500">
                    {doc.status === "processing"
                      ? "Reading and analysing…"
                      : doc.status === "failed"
                        ? doc.error
                        : `${DOCUMENT_TYPE_LABELS[doc.document_type ?? "other"] ?? "Document"} · ${doc.page_count} pages${doc.ocr_pages.length ? " · OCR" : ""}`}
                  </span>
                </span>
              </button>
              <div className="flex shrink-0 gap-0.5 opacity-100 sm:opacity-0 sm:group-hover:opacity-100">
                {doc.status === "ready" && (
                  <Link
                    to={`/cases/${caseData.id}/documents/${doc.id}`}
                    className="rounded p-1 text-slate-500 hover:bg-white hover:text-ink-800"
                    title="Read document"
                    aria-label={`Read ${doc.filename}`}
                  >
                    <BookOpen className="size-4" />
                  </Link>
                )}
                {doc.status === "failed" && doc.page_count > 0 && (
                  <button onClick={() => retry(doc)} className="rounded p-1 text-slate-500 hover:bg-white" title="Retry analysis" aria-label="Retry analysis">
                    <RotateCw className="size-4" />
                  </button>
                )}
                <button onClick={() => remove(doc)} className="rounded p-1 text-slate-500 hover:bg-white hover:text-red-600" title="Delete" aria-label={`Delete ${doc.filename}`}>
                  <Trash2 className="size-4" />
                </button>
              </div>
            </div>
          </li>
        ))}
      </ul>
      {caseData.documents.length === 0 && (
        <p className="mt-4 flex items-center gap-2 text-sm text-slate-500">
          <FileText className="size-4" aria-hidden /> No documents yet.
        </p>
      )}
    </Card>
  );
}

function StatusIcon({ status }: { status: DocumentSummary["status"] }) {
  if (status === "processing") return <Loader2 className="mt-0.5 size-4 shrink-0 animate-spin text-brass-500" aria-label="Processing" />;
  if (status === "failed") return <AlertTriangle className="mt-0.5 size-4 shrink-0 text-red-500" aria-label="Failed" />;
  return <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-emerald-600" aria-label="Ready" />;
}
