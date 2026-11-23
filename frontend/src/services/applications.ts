import type {
  ApplicationCardRead,
  ApplicationCreatePayload,
  ApplicationDetailRead,
  ApplicationListFilters,
  ApplicationStatus,
  ApplicationUpdatePayload,
  InterviewPrepGenerateRequest,
  InterviewPrepRead,
  KanbanBoardResponse,
} from "../types/application";
import { API_V1_BASE_URL, requestJson, requestVoid } from "./api";

function buildApplicationQueryParams(filters?: ApplicationListFilters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters?.status) {
    params.set("status", filters.status);
  }
  if (filters?.search?.trim()) {
    params.set("search", filters.search.trim());
  }
  if (filters?.master_profile_id) {
    params.set("master_profile_id", filters.master_profile_id);
  }
  if (filters?.platform?.trim()) {
    params.set("platform", filters.platform.trim());
  }
  if (typeof filters?.has_deadline === "boolean") {
    params.set("has_deadline", String(filters.has_deadline));
  }
  if (typeof filters?.has_resume === "boolean") {
    params.set("has_resume", String(filters.has_resume));
  }
  return params;
}

export async function listKanbanApplications(
  filters?: ApplicationListFilters,
  signal?: AbortSignal,
): Promise<KanbanBoardResponse> {
  const query = buildApplicationQueryParams(filters).toString();
  const suffix = query ? `?${query}` : "";
  return requestJson<KanbanBoardResponse>(`${API_V1_BASE_URL}/applications${suffix}`, {
    signal,
  });
}

export function getApplicationsExportCsvUrl(filters?: ApplicationListFilters): string {
  const query = buildApplicationQueryParams(filters).toString();
  const suffix = query ? `?${query}` : "";
  return `${API_V1_BASE_URL}/applications/export.csv${suffix}`;
}

export async function createManualApplication(
  payload: ApplicationCreatePayload,
): Promise<ApplicationDetailRead> {
  return requestJson<ApplicationDetailRead>(`${API_V1_BASE_URL}/applications`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function getApplicationDetail(
  applicationId: string,
  signal?: AbortSignal,
): Promise<ApplicationDetailRead> {
  return requestJson<ApplicationDetailRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}`,
    { signal },
  );
}

export async function updateApplication(
  applicationId: string,
  payload: ApplicationUpdatePayload,
): Promise<ApplicationDetailRead> {
  return requestJson<ApplicationDetailRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export async function moveApplication(
  applicationId: string,
  payload: { status: ApplicationStatus; board_position: number; note?: string | null },
): Promise<ApplicationCardRead> {
  return requestJson<ApplicationCardRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}/move`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export async function deleteApplication(applicationId: string): Promise<void> {
  return requestVoid(`${API_V1_BASE_URL}/applications/${applicationId}`, {
    method: "DELETE",
  });
}

export async function getInterviewPrep(
  applicationId: string,
  signal?: AbortSignal,
): Promise<InterviewPrepRead> {
  return requestJson<InterviewPrepRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}/interview-prep`,
    { signal },
  );
}

export async function generateInterviewPrep(
  applicationId: string,
  payload: InterviewPrepGenerateRequest = {},
): Promise<InterviewPrepRead> {
  return requestJson<InterviewPrepRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}/interview-prep`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}
