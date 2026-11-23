import type { DashboardSummaryResponse } from "../types/dashboard";
import { API_V1_BASE_URL, requestJson } from "./api";

export function getDashboardSummary(signal?: AbortSignal): Promise<DashboardSummaryResponse> {
  return requestJson<DashboardSummaryResponse>(`${API_V1_BASE_URL}/dashboard/summary`, {
    signal,
  });
}
