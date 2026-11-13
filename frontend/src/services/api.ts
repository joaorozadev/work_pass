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

export async function fetchApiHealth(): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_ORIGIN}/health`);
  if (!response.ok) {
    throw new Error("Nao foi possivel conectar ao servidor do WorkPass.");
  }
  return (await response.json()) as HealthResponse;
}
