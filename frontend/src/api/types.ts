// Mirrors backend/app/schemas.py — keep in sync.

export type Plan = "free" | "pro";
export type CaseType = "criminal" | "civil";
export type DocumentStatus = "processing" | "ready" | "failed";

export interface Usage {
  documents_used: number;
  documents_limit: number;
  ai_requests_used: number;
  ai_requests_limit: number;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
  plan: Plan;
  plan_expires_at: string | null;
  usage: Usage;
}

export interface DocumentSummary {
  id: string;
  case_id: string;
  filename: string;
  language: string;
  status: DocumentStatus;
  error: string | null;
  page_count: number;
  ocr_pages: number[];
  created_at: string;
  document_type: string | null;
}

export interface CaseSummary {
  id: string;
  title: string;
  case_type: CaseType;
  court: string | null;
  case_number: string | null;
  acting_for: string | null;
  created_at: string;
  updated_at: string;
  document_count: number;
}

export interface BriefDate {
  date: string;
  event: string;
  document_id: string | null;
  document_name: string | null;
}

export interface Brief {
  synopsis: string;
  list_of_dates: BriefDate[];
  issues: string[];
  gaps: string[];
}

export interface CaseDetail extends CaseSummary {
  notes: string | null;
  brief: Brief | null;
  brief_generated_at: string | null;
  documents: DocumentSummary[];
}

export interface CaseInput {
  title: string;
  case_type: CaseType;
  court?: string | null;
  case_number?: string | null;
  acting_for?: string | null;
  notes?: string | null;
}

export interface LawMapping {
  old_code: string;
  old_section: string;
  new_code: string;
  new_section: string | null;
  subject: string;
  note: string | null;
}

export interface Insights {
  document_type: string;
  title: string | null;
  court: string | null;
  case_number: string | null;
  date: string | null;
  judges: string[];
  petitioners: string[];
  respondents: string[];
  summary: string;
  facts: string[];
  issues: string[];
  arguments: { petitioner: string[]; respondent: string[] };
  relief_sought: string[];
  decision: string | null;
  ratio_decidendi: string[];
  obiter_dicta: string[];
  statutes: { act: string; section: string; context: string | null }[];
  cited_cases: { name: string; citation: string | null; treatment: string | null }[];
  key_dates: { date: string; event: string; page: number | null }[];
}

export interface Analysis {
  title_guess: string | null;
  statutes_detected: { code: string; section: string; page: number }[];
  citations_detected: { citation: string; page: number }[];
  law_mappings: { old_code: string; old_section: string; page: number; mapping: LawMapping | null }[];
  insights: Insights | null;
  insights_error: string | null;
}

export interface DocumentDetail extends DocumentSummary {
  analysis: Analysis | null;
}

export interface Source {
  label: string;
  document_id: string;
  document_name: string;
  page: number;
  excerpt: string;
}

export interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources: Source[];
  created_at: string;
}

export interface CaseLawRef {
  old_code: string;
  old_section: string;
  mapping: LawMapping | null;
  occurrences: { document_id: string; document_name: string; page: number }[];
}

export interface Meta {
  languages: Record<string, string>;
  max_upload_mb: number;
  max_pages: number;
  ai_enabled: boolean;
}

export interface PlanInfo {
  billing_enabled: boolean;
  razorpay_key_id: string | null;
  pro_price_inr: number;
  pro_period_days: number;
  limits: Record<Plan, { document: number; ai_request: number }>;
}

export interface Order {
  order_id: string;
  amount_paise: number;
  currency: string;
  key_id: string;
}
