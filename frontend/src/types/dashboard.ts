import type { ApplicationStatus } from "./application";
import type { JobSource, WorkModel } from "./jobPosting";

export interface OnboardingChecklistStatus {
  has_master_profile: boolean;
  has_ai_provider_configured: boolean;
  has_collected_jobs: boolean;
  has_tailored_resume: boolean;
  has_kanban_application: boolean;
  has_imap_configured: boolean;
  completed_steps: number;
  total_steps: number;
}

export interface FunnelMetricsSummary {
  total_applications: number;
  active_applications: number;
  interviews_count: number;
  offers_count: number;
  response_rate_pct: number;
  upcoming_deadlines_count: number;
  overdue_deadlines_count: number;
}

export interface DashboardUpcomingDeadline {
  application_id: string;
  company_name: string;
  role_title: string;
  status: ApplicationStatus;
  next_action_date: string;
  is_overdue: boolean;
  master_profile_name: string | null;
}

export interface DashboardTopJob {
  id: string;
  title: string;
  company_name: string;
  location: string | null;
  work_model: WorkModel;
  ats_score: number;
  source: JobSource;
  is_saved_application: boolean;
}

export interface DashboardSummaryResponse {
  onboarding: OnboardingChecklistStatus;
  funnel: FunnelMetricsSummary;
  upcoming_deadlines: DashboardUpcomingDeadline[];
  top_jobs: DashboardTopJob[];
  profiles_count: number;
  active_ai_providers_count: number;
}
