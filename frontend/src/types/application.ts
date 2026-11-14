export type ApplicationStatus =
  | "SAVED"
  | "TAILORING"
  | "APPLIED"
  | "SCREENING"
  | "TECHNICAL_TEST"
  | "INTERVIEW"
  | "OFFER"
  | "REJECTED"
  | "WITHDRAWN";

export interface StatusHistoryEntry {
  from_status: ApplicationStatus | null;
  to_status: ApplicationStatus;
  changed_at: string;
  source: string;
  note: string | null;
}

export interface EmailEventRead {
  id: string;
  application_id: string;
  message_uid: string;
  sender_email: string;
  sender_name: string | null;
  subject: string;
  received_at: string;
  snippet: string;
  detected_status: ApplicationStatus;
  confidence_score: number;
  extracted_metadata: {
    interview_link?: string | null;
    deadline?: string | null;
    recruiter_name?: string | null;
    action_required?: string | null;
    summary?: string | null;
    llm_provider_used?: string | null;
    [key: string]: unknown;
  };
}

export interface TailoredResumeSummaryRead {
  id: string;
  master_profile_id: string | null;
  ats_score_before: number;
  ats_score_after: number;
  llm_provider_used: string;
  has_pdf: boolean;
  has_docx: boolean;
  created_at: string;
}

export interface ApplicationCardRead {
  id: string;
  job_posting_id: string | null;
  company_name: string;
  role_title: string;
  job_url: string | null;
  platform: string | null;
  status: ApplicationStatus;
  board_position: number;
  applied_at: string | null;
  created_at: string;
  last_status_change_at: string;
  next_action_date: string | null;
  notes: string | null;
  tailored_resumes_count: number;
  latest_tailored_resume_id: string | null;
  latest_ats_score_after: number | null;
  job_ats_score: number | null;
  email_events_count: number;
  latest_email_subject: string | null;
  latest_email_at: string | null;
}

export interface ApplicationDetailRead extends ApplicationCardRead {
  status_history: StatusHistoryEntry[];
  tailored_resumes: TailoredResumeSummaryRead[];
  email_events: EmailEventRead[];
}

export interface KanbanBoardResponse {
  items: ApplicationCardRead[];
  total: number;
}

export interface ApplicationCreatePayload {
  company_name: string;
  role_title: string;
  job_url?: string | null;
  platform?: string | null;
  status: ApplicationStatus;
  notes?: string | null;
  next_action_date?: string | null;
}

export interface ApplicationUpdatePayload {
  company_name?: string;
  role_title?: string;
  job_url?: string | null;
  platform?: string | null;
  status?: ApplicationStatus;
  applied_at?: string | null;
  next_action_date?: string | null;
  notes?: string | null;
  status_note?: string | null;
}
