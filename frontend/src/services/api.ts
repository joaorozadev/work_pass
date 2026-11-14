/**
 * Cliente HTTP base para comunicacao com o backend FastAPI do WorkPass.
 */

const API_BASE_ORIGIN =
  (import.meta.env.VITE_API_ORIGIN as string | undefined) ?? "http://127.0.0.1:8000";

export const API_V1_BASE_URL = `${API_BASE_ORIGIN}/api/v1`;

export interface HealthResponse {
  status: string;
  database: string;
  service: string;
}

interface ValidationIssue {
  loc?: (string | number)[];
  msg?: string;
}

export async function parseErrorMessage(response: Response): Promise<string> {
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

export function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === "AbortError") ||
    (error instanceof Error && error.name === "AbortError")
  );
}

export async function requestJson<T>(
  input: RequestInfo,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(input, init);
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as T;
}

export async function requestVoid(
  input: RequestInfo,
  init?: RequestInit,
): Promise<void> {
  const response = await fetch(input, init);
  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
}

export async function fetchApiHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_ORIGIN}/health`);
  if (!response.ok) {
    throw new Error("Não foi possível conectar ao servidor do WorkPass.");
  }
  return (await response.json()) as HealthResponse;
}
