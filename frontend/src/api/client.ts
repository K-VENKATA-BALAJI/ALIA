import type {
  CaseDetail,
  CaseInput,
  CaseLawRef,
  CaseSummary,
  DocumentDetail,
  LawMapping,
  Message,
  Meta,
  Order,
  PlanInfo,
  User,
} from "./types";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function errorMessage(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    // FastAPI validation errors: [{ msg: "..." }]
    if (Array.isArray(detail) && detail[0] && typeof detail[0].msg === "string") {
      return String(detail[0].msg).replace(/^Value error, /, "");
    }
  }
  return fallback;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");

  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...init, headers, credentials: "same-origin" });
  } catch {
    throw new ApiError(0, "Cannot reach the server. Check your internet connection.");
  }
  if (response.status === 204) return undefined as T;

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(response.status, errorMessage(body, `Request failed (${response.status}).`));
  return body as T;
}

const json = (method: string, data?: unknown): RequestInit => ({
  method,
  body: data === undefined ? undefined : JSON.stringify(data),
});

export const api = {
  // Auth
  me: () => request<User>("/auth/me"),
  register: (data: { email: string; password: string; full_name: string }) =>
    request<User>("/auth/register", json("POST", data)),
  login: (data: { email: string; password: string }) => request<User>("/auth/login", json("POST", data)),
  logout: () => request<void>("/auth/logout", json("POST")),
  deleteAccount: (password: string) => request<void>("/auth/me", json("DELETE", { password })),

  // Meta
  meta: () => request<Meta>("/meta"),

  // Cases
  listCases: () => request<CaseSummary[]>("/cases"),
  getCase: (id: string) => request<CaseDetail>(`/cases/${id}`),
  createCase: (data: CaseInput) => request<CaseDetail>("/cases", json("POST", data)),
  updateCase: (id: string, data: Partial<CaseInput>) => request<CaseDetail>(`/cases/${id}`, json("PATCH", data)),
  deleteCase: (id: string) => request<void>(`/cases/${id}`, json("DELETE")),
  generateBrief: (id: string) => request<CaseDetail>(`/cases/${id}/brief`, json("POST")),
  briefDocxUrl: (id: string) => `/api/cases/${id}/brief.docx`,
  caseLaws: (id: string) => request<CaseLawRef[]>(`/cases/${id}/laws`),

  // Documents
  uploadDocument: (caseId: string, file: File, language: string) => {
    const form = new FormData();
    form.append("file", file);
    form.append("language", language);
    return request<DocumentDetail>(`/cases/${caseId}/documents`, { method: "POST", body: form });
  },
  getDocument: (id: string) => request<DocumentDetail>(`/documents/${id}`),
  getPages: (id: string) => request<{ pages: string[]; ocr_pages: number[] }>(`/documents/${id}/pages`),
  deleteDocument: (id: string) => request<void>(`/documents/${id}`, json("DELETE")),
  reanalyse: (id: string) => request<DocumentDetail>(`/documents/${id}/reanalyse`, json("POST")),
  translatePage: (id: string, page: number) =>
    request<{ page: number; text: string }>(`/documents/${id}/pages/${page}/translate`, json("POST")),

  // Assistant
  messages: (caseId: string) => request<Message[]>(`/cases/${caseId}/messages`),
  ask: (caseId: string, question: string) => request<Message[]>(`/cases/${caseId}/messages`, json("POST", { question })),
  clearMessages: (caseId: string) => request<void>(`/cases/${caseId}/messages`, json("DELETE")),
  explain: (text: string) => request<{ explanation: string }>("/explain", json("POST", { text })),

  // Laws
  lawLookup: (code: string, section: string) =>
    request<LawMapping>(`/laws/lookup?${new URLSearchParams({ code, section })}`),
  lawSearch: (q: string) => request<LawMapping[]>(`/laws/search?${new URLSearchParams({ q })}`),

  // Billing
  plans: () => request<PlanInfo>("/billing/plans"),
  createOrder: () => request<Order>("/billing/orders", json("POST")),
  verifyPayment: (data: { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string }) =>
    request<User>("/billing/verify", json("POST", data)),
};
