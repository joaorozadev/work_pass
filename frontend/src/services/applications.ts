import type {
  ApplicationCardRead,
  ApplicationCreatePayload,
  ApplicationDetailRead,
  ApplicationStatus,
  ApplicationUpdatePayload,
  KanbanBoardResponse,
} from "../types/application";
import { API_V1_BASE_URL, parseErrorMessage, requestJson } from "./api";

export async function listKanbanApplications(filters?: {
  status?: ApplicationStatus | "";
  search?: string;
}): Promise<KanbanBoardResponse> {
  const params = new URLSearchParams();
  if (filters?.status) {
    params.set("status", filters.status);
  }
  if (filters?.search?.trim()) {
    params.set("search", filters.search.trim());
  }
  const query = params.toString();
  const suffix = query ? `?${query}` : "";
  return requestJson<KanbanBoardResponse>(`${API_V1_BASE_URL}/applications${suffix}`);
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
): Promise<ApplicationDetailRead> {
  return requestJson<ApplicationDetailRead>(
    `${API_V1_BASE_URL}/applications/${applicationId}`,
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
  const response = await fetch(`${API_V1_BASE_URL}/applications/${applicationId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
}
