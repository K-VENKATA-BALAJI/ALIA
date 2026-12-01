import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api } from "./client";
import type { CaseInput } from "./types";

export const keys = {
  me: ["me"] as const,
  meta: ["meta"] as const,
  cases: ["cases"] as const,
  case: (id: string) => ["case", id] as const,
  document: (id: string) => ["document", id] as const,
  pages: (id: string) => ["pages", id] as const,
  messages: (caseId: string) => ["messages", caseId] as const,
  caseLaws: (caseId: string) => ["caseLaws", caseId] as const,
  plans: ["plans"] as const,
};

export function useMe() {
  return useQuery({
    queryKey: keys.me,
    queryFn: async () => {
      try {
        return await api.me();
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null;
        throw error;
      }
    },
    staleTime: 60_000,
  });
}

export function useMeta() {
  return useQuery({ queryKey: keys.meta, queryFn: api.meta, staleTime: Infinity });
}

export function useCases() {
  return useQuery({ queryKey: keys.cases, queryFn: api.listCases });
}

export function useCase(id: string) {
  return useQuery({
    queryKey: keys.case(id),
    queryFn: () => api.getCase(id),
    // Poll while any document is still being processed.
    refetchInterval: (query) => (query.state.data?.documents.some((d) => d.status === "processing") ? 3000 : false),
  });
}

export function useDocument(id: string | undefined) {
  return useQuery({
    queryKey: keys.document(id ?? ""),
    queryFn: () => api.getDocument(id!),
    enabled: Boolean(id),
    refetchInterval: (query) => (query.state.data?.status === "processing" ? 3000 : false),
  });
}

export function usePages(id: string) {
  return useQuery({ queryKey: keys.pages(id), queryFn: () => api.getPages(id), staleTime: Infinity });
}

export function useMessages(caseId: string) {
  return useQuery({ queryKey: keys.messages(caseId), queryFn: () => api.messages(caseId) });
}

export function useCaseLaws(caseId: string) {
  return useQuery({ queryKey: keys.caseLaws(caseId), queryFn: () => api.caseLaws(caseId) });
}

export function usePlans() {
  return useQuery({ queryKey: keys.plans, queryFn: api.plans, staleTime: 5 * 60_000 });
}

export function useCreateCase() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (data: CaseInput) => api.createCase(data),
    onSuccess: () => qc.invalidateQueries({ queryKey: keys.cases }),
  });
}

/** Refresh the user (usage counters) after any metered action. */
export function useRefreshUsage() {
  const qc = useQueryClient();
  return () => qc.invalidateQueries({ queryKey: keys.me });
}
