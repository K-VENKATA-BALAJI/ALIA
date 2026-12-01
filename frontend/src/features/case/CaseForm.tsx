import { type FormEvent, useState } from "react";

import type { CaseDetail, CaseInput, CaseType } from "../../api/types";
import { Button, ErrorNote, Field, cx, inputClass } from "../../components/ui";

const SIDES: Record<CaseType, string[]> = {
  criminal: ["accused", "complainant", "victim", "prosecution", "petitioner", "respondent"],
  civil: ["plaintiff", "defendant", "petitioner", "respondent", "appellant"],
};

interface Props {
  initial?: Partial<CaseDetail>;
  submitLabel: string;
  onSubmit: (data: CaseInput) => Promise<unknown>;
}

export function CaseForm({ initial, submitLabel, onSubmit }: Props) {
  const [caseType, setCaseType] = useState<CaseType>(initial?.case_type ?? "criminal");
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);

  const submit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const text = (name: string) => String(f.get(name) ?? "").trim() || null;
    setPending(true);
    setError(null);
    try {
      await onSubmit({
        title: text("title") ?? "",
        case_type: caseType,
        court: text("court"),
        case_number: text("case_number"),
        acting_for: text("acting_for"),
        notes: text("notes"),
      });
    } catch (err) {
      setError(err);
      setPending(false);
    }
  };

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field
        label="Case title"
        name="title"
        required
        maxLength={200}
        defaultValue={initial?.title}
        placeholder="e.g. State of Andhra Pradesh v. Ravi Kumar"
      />
      <fieldset>
        <legend className="mb-1 text-sm font-medium text-slate-700">Type</legend>
        <div className="grid grid-cols-2 gap-2">
          {(["criminal", "civil"] as const).map((type) => (
            <button
              type="button"
              key={type}
              onClick={() => setCaseType(type)}
              aria-pressed={caseType === type}
              className={cx(
                "rounded-lg border px-3 py-2 text-sm font-medium capitalize",
                caseType === type ? "border-ink-700 bg-ink-50 text-ink-900" : "border-slate-300 text-slate-600 hover:bg-slate-50",
              )}
            >
              {type}
            </button>
          ))}
        </div>
      </fieldset>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Court" name="court" maxLength={200} defaultValue={initial?.court ?? ""} placeholder="e.g. High Court of AP" />
        <Field label="Case number" name="case_number" maxLength={100} defaultValue={initial?.case_number ?? ""} placeholder="e.g. Crl.P. 1234/2024" />
      </div>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">You are acting for</span>
        <input name="acting_for" list="sides" maxLength={100} defaultValue={initial?.acting_for ?? ""} className={inputClass} placeholder="Optional" />
        <datalist id="sides">
          {SIDES[caseType].map((s) => (
            <option key={s} value={s} />
          ))}
        </datalist>
        <span className="mt-1 block text-xs text-slate-500">Used to frame the synopsis from your client's side.</span>
      </label>
      <label className="block">
        <span className="mb-1 block text-sm font-medium text-slate-700">Notes</span>
        <textarea name="notes" rows={3} maxLength={5000} defaultValue={initial?.notes ?? ""} className={inputClass} placeholder="Anything ALIA should know (optional)" />
      </label>
      <ErrorNote error={error} />
      <Button type="submit" loading={pending} className="w-full">
        {submitLabel}
      </Button>
    </form>
  );
}
