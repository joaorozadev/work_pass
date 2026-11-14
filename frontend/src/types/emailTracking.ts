import type { ApplicationStatus } from "./application";

export interface EmailSyncReport {
  started_at: string;
  finished_at: string;
  scanned_messages: number;
  already_processed_skipped: number;
  privacy_filtered_skipped: number;
  classified_count: number;
  applications_updated: number;
  applications_created: number;
  llm_failures: number;
  warnings: string[];
}

export interface EmailTestConnectionResponse {
  ok: boolean;
  host: string;
  port: number;
  readonly_verified: boolean;
  inbox_message_count: number | null;
  message: string;
}

export interface EmailEventListItem {
  id: string;
  application_id: string;
  company_name: string;
  role_title: string;
  application_status: ApplicationStatus;
  message_uid: string;
  sender_email: string;
  sender_name: string | null;
  subject: string;
  received_at: string;
  snippet: string;
  detected_status: ApplicationStatus;
  confidence_score: number;
  extracted_metadata: Record<string, unknown>;
}

export interface ImapSyncStatusResponse {
  imap_enabled: boolean;
  imap_configured: boolean;
  imap_host: string;
  imap_port: number;
  imap_user_masked: string | null;
  sync_interval_minutes: number;
  is_running: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  last_report: EmailSyncReport | null;
}
