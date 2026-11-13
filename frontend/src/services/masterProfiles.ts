import type {
  MasterProfileImportPreview,
  MasterProfilePayload,
  MasterProfileRead,
} from "../types/masterProfile";
import { API_V1_BASE_URL } from "./api";

interface ValidationIssue {
  loc?: (string | number)[];
  msg?: string;
}

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as {
      detail?: string | ValidationIssue[];
    };
    if (typeof body.detail === "string" && body.detail.trim()) {
      return body.detail;
    }
    if (Array.isArray(body.detail) && body.detail.length > 0) {
      return body.detail
        .map((issue) => {
          const field = issue.loc?.slice(1).join(".") || "campo";
          return `${field}: ${issue.msg ?? "valor inválido"}`;
        })
        .join(" | ");
    }
  } catch {
    // Fallback para resposta sem corpo JSON
  }
  return `Erro na requisição (HTTP ${response.status}).`;
}

async function requestJson<T>(input: RequestInfo, init?: RequestInit): Promise<T> {
  const response = await fetch(input, init);
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as T;
}

export function listMasterProfiles(): Promise<MasterProfileRead[]> {
  return requestJson<MasterProfileRead[]>(`${API_V1_BASE_URL}/master-profiles`);
}

export function createMasterProfile(
  payload: MasterProfilePayload,
): Promise<MasterProfileRead> {
  return requestJson<MasterProfileRead>(`${API_V1_BASE_URL}/master-profiles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export function replaceMasterProfile(
  profileId: string,
  payload: MasterProfilePayload,
): Promise<MasterProfileRead> {
  return requestJson<MasterProfileRead>(
    `${API_V1_BASE_URL}/master-profiles/${profileId}`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
}

export function setDefaultMasterProfile(
  profileId: string,
): Promise<MasterProfileRead> {
  return requestJson<MasterProfileRead>(
    `${API_V1_BASE_URL}/master-profiles/${profileId}/set-default`,
    { method: "POST" },
  );
}

export async function deleteMasterProfile(profileId: string): Promise<void> {
  const response = await fetch(`${API_V1_BASE_URL}/master-profiles/${profileId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
}

export function importProfileFromResume(
  file: File,
  profileName: string,
): Promise<MasterProfileImportPreview> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("profile_name", profileName.trim() || "Importado");

  return requestJson<MasterProfileImportPreview>(
    `${API_V1_BASE_URL}/master-profiles/import`,
    {
      method: "POST",
      body: formData,
    },
  );
}
