import type {
  LLMProvidersStatusResponse,
  TailorGenerateRequest,
  TailorOptimizeAtsRequest,
  TailorPromoteSkillRequest,
  TailoredResumeRead,
  TailoredResumeUpdate,
} from "../types/tailoredResume";
import { API_V1_BASE_URL, requestJson } from "./api";

export async function getLlmProvidersStatus(
  signal?: AbortSignal,
): Promise<LLMProvidersStatusResponse> {
  return requestJson<LLMProvidersStatusResponse>(
    `${API_V1_BASE_URL}/tailor/providers-status`,
    { signal },
  );
}

export async function listTailoredResumes(
  filters?: {
    job_posting_id?: string | null;
    application_id?: string | null;
    limit?: number;
  },
  signal?: AbortSignal,
): Promise<TailoredResumeRead[]> {
  const params = new URLSearchParams();
  if (filters?.job_posting_id) {
    params.set("job_posting_id", filters.job_posting_id);
  }
  if (filters?.application_id) {
    params.set("application_id", filters.application_id);
  }
  if (filters?.limit) {
    params.set("limit", String(filters.limit));
  }
  const query = params.toString();
  const suffix = query ? `?${query}` : "";
  return requestJson<TailoredResumeRead[]>(`${API_V1_BASE_URL}/tailor${suffix}`, { signal });
}

export async function generateTailoredResume(
  payload: TailorGenerateRequest,
): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(`${API_V1_BASE_URL}/tailor/generate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getTailoredResumeDetail(resumeId: string): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(`${API_V1_BASE_URL}/tailor/${resumeId}`);
}

export async function updateTailoredResume(
  resumeId: string,
  payload: TailoredResumeUpdate,
): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(`${API_V1_BASE_URL}/tailor/${resumeId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function optimizeTailoredResumeAts(
  resumeId: string,
  payload: TailorOptimizeAtsRequest = {},
): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(`${API_V1_BASE_URL}/tailor/${resumeId}/optimize-ats`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function promoteSkillToTailoredResume(
  resumeId: string,
  payload: TailorPromoteSkillRequest,
): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(`${API_V1_BASE_URL}/tailor/${resumeId}/promote-skill`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function restoreAiVersion(resumeId: string): Promise<TailoredResumeRead> {
  return requestJson<TailoredResumeRead>(
    `${API_V1_BASE_URL}/tailor/${resumeId}/restore-ai-version`,
    { method: "POST" },
  );
}

export function getTailoredDownloadUrl(
  resumeId: string,
  format: "pdf" | "docx",
  cacheKey?: string | number,
): string {
  const base = `${API_V1_BASE_URL}/tailor/${resumeId}/download/${format}`;
  return cacheKey !== undefined ? `${base}?v=${encodeURIComponent(String(cacheKey))}` : base;
}
