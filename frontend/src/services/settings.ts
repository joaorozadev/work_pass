import type { AppSettingsRead, AppSettingsUpdate } from "../types/settings";
import { API_V1_BASE_URL, requestJson } from "./api";

export async function getAppSettings(signal?: AbortSignal): Promise<AppSettingsRead> {
  return requestJson<AppSettingsRead>(`${API_V1_BASE_URL}/settings`, { signal });
}

export async function updateAppSettings(
  payload: AppSettingsUpdate,
): Promise<AppSettingsRead> {
  return requestJson<AppSettingsRead>(`${API_V1_BASE_URL}/settings`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
