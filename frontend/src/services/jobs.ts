import type {
  CollectorStatusResponse,
  JobCollectReport,
  JobCollectRequest,
  JobListResponse,
  JobManualCaptureRequest,
  JobPostingRead,
  JobRescoreResponse,
  JobSaveApplicationResponse,
  JobSource,
  WorkModel,
} from "../types/jobPosting";
import { API_V1_BASE_URL, requestJson } from "./api";

export interface JobListFilters {
  source?: JobSource | "";
  work_model?: WorkModel | "";
  seniority?: string;
  min_score?: number;
  search?: string;
  include_hidden?: boolean;
  profile_id?: string | null;
  limit?: number;
  offset?: number;
}

export function listJobs(
  filters: JobListFilters = {},
  signal?: AbortSignal,
): Promise<JobListResponse> {
  const params = new URLSearchParams();
  if (filters.source) {
    params.set("source", filters.source);
  }
  if (filters.work_model) {
    params.set("work_model", filters.work_model);
  }
  if (filters.seniority) {
    params.set("seniority", filters.seniority);
  }
  if (typeof filters.min_score === "number" && filters.min_score > 0) {
    params.set("min_score", String(filters.min_score));
  }
  if (filters.search && filters.search.trim()) {
    params.set("search", filters.search.trim());
  }
  if (filters.include_hidden) {
    params.set("include_hidden", "true");
  }
  if (filters.profile_id) {
    params.set("profile_id", filters.profile_id);
  }
  if (typeof filters.limit === "number") {
    params.set("limit", String(filters.limit));
  }
  if (typeof filters.offset === "number" && filters.offset > 0) {
    params.set("offset", String(filters.offset));
  }

  const query = params.toString();
  return requestJson<JobListResponse>(
    `${API_V1_BASE_URL}/jobs${query ? `?${query}` : ""}`,
    { signal },
  );
}

export function getJobDetail(
  jobId: string,
  profileId?: string | null,
  signal?: AbortSignal,
): Promise<JobPostingRead> {
  const query = profileId ? `?profile_id=${encodeURIComponent(profileId)}` : "";
  return requestJson<JobPostingRead>(`${API_V1_BASE_URL}/jobs/${jobId}${query}`, { signal });
}

export function collectJobs(payload: JobCollectRequest): Promise<JobCollectReport> {
  return requestJson<JobCollectReport>(`${API_V1_BASE_URL}/jobs/collect`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function captureManualJob(
  payload: JobManualCaptureRequest,
): Promise<JobPostingRead> {
  return requestJson<JobPostingRead>(`${API_V1_BASE_URL}/jobs/capture`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function rescoreJobs(profileId: string | null): Promise<JobRescoreResponse> {
  return requestJson<JobRescoreResponse>(`${API_V1_BASE_URL}/jobs/rescore`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile_id: profileId }),
  });
}

export function updateJobVisibility(
  jobId: string,
  isHidden: boolean,
): Promise<JobPostingRead> {
  return requestJson<JobPostingRead>(`${API_V1_BASE_URL}/jobs/${jobId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ is_hidden: isHidden }),
  });
}

export function saveJobToApplication(
  jobId: string,
): Promise<JobSaveApplicationResponse> {
  return requestJson<JobSaveApplicationResponse>(
    `${API_V1_BASE_URL}/jobs/${jobId}/save-application`,
    { method: "POST" },
  );
}

export function getCollectorStatus(signal?: AbortSignal): Promise<CollectorStatusResponse> {
  return requestJson<CollectorStatusResponse>(
    `${API_V1_BASE_URL}/jobs/collector-status`,
    { signal },
  );
}
