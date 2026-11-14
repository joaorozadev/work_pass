import type {
  EmailEventListItem,
  EmailSyncReport,
  EmailTestConnectionResponse,
  ImapSyncStatusResponse,
} from "../types/emailTracking";
import { API_V1_BASE_URL, requestJson } from "./api";

export async function getImapStatus(signal?: AbortSignal): Promise<ImapSyncStatusResponse> {
  return requestJson<ImapSyncStatusResponse>(`${API_V1_BASE_URL}/emails/status`, { signal });
}

export async function listEmailEvents(
  limit = 30,
  signal?: AbortSignal,
): Promise<EmailEventListItem[]> {
  return requestJson<EmailEventListItem[]>(
    `${API_V1_BASE_URL}/emails/events?limit=${limit}`,
    { signal },
  );
}

export async function testImapConnection(payload?: {
  imap_host?: string;
  imap_port?: number;
  imap_user?: string;
  imap_app_password?: string;
}): Promise<EmailTestConnectionResponse> {
  return requestJson<EmailTestConnectionResponse>(
    `${API_V1_BASE_URL}/emails/test-connection`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload ?? {}),
    },
  );
}

export async function syncImapEmailsNow(payload?: {
  lookback_days?: number;
  max_messages?: number;
}): Promise<EmailSyncReport> {
  return requestJson<EmailSyncReport>(`${API_V1_BASE_URL}/emails/sync`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload ?? {}),
  });
}
