/** Indian court convention: DD.MM.YYYY. Non-ISO values (e.g. "March 2019") are shown as written. */
export function courtDate(value: string | null | undefined): string {
  if (!value) return "—";
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  return match ? `${match[3]}.${match[2]}.${match[1]}` : value;
}

export function relativeDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
}

export const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  judgment: "Judgment",
  order: "Order",
  fir: "FIR",
  chargesheet: "Charge-sheet",
  petition: "Petition",
  plaint: "Plaint",
  written_statement: "Written statement",
  affidavit: "Affidavit",
  notice: "Notice",
  contract: "Contract",
  evidence: "Evidence",
  other: "Document",
};

export function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
