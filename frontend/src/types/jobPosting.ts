import type { ApplicationStatus } from "./application";
export type { ApplicationStatus };

export type JobSource =
  | "LINKEDIN"
  | "GUPY"
  | "INDEED"
  | "GLASSDOOR"
  | "PROGRAMATHOR"
  | "VAGAS_COM"
  | "INHIRE"
  | "MANUAL_URL";

export type WorkModel = "REMOTE" | "HYBRID" | "ONSITE" | "UNSPECIFIED";

export interface ExtractedKeywords {
  hard_skills?: string[];
  required_skills?: string[];
  nice_to_have_skills?: string[];
  domain_keywords?: string[];
  detected_seniority?: string | null;
  detected_work_model?: WorkModel;
}

export interface ATSBreakdown {
  profile_id?: string | null;
  profile_name?: string | null;
  matched_skills?: string[];
  missing_skills?: string[];
  hard_skills_score?: number;
  title_match_score?: number;
  domain_keywords_score?: number;
  structure_score?: number;
  recommendations?: string[];
}

export interface JobPostingRead {
  id: string;
  external_id: string | null;
  dedup_hash: string;
  source: JobSource;
  title: string;
  company_name: string;
  location: string | null;
  work_model: WorkModel;
  seniority: string | null;
  salary_range: string | null;
  url: string;
  description_raw: string;
  extracted_keywords: ExtractedKeywords;
  ats_score: number;
  ats_breakdown: ATSBreakdown;
  is_hidden: boolean;
  scraped_at: string;
  published_at: string | null;
  is_saved_application: boolean;
  application_id: string | null;
}

export interface JobListResponse {
  items: JobPostingRead[];
  total: number;
  evaluated_profile_id: string | null;
  evaluated_profile_name: string | null;
}

export interface JobCollectRequest {
  search_terms: string[];
  sources: JobSource[];
  location: string;
  work_model: WorkModel | null;
  results_per_source: number;
  profile_id: string | null;
}

export interface SourceCollectSummary {
  source: JobSource;
  fetched: number;
  inserted: number;
  duplicates_skipped: number;
  error: string | null;
}

export interface JobCollectReport {
  started_at: string;
  finished_at: string;
  total_fetched: number;
  total_inserted: number;
  total_duplicates_skipped: number;
  sources: SourceCollectSummary[];
}

export interface JobManualCaptureRequest {
  url?: string | null;
  raw_text?: string | null;
  title?: string | null;
  company_name?: string | null;
  location?: string | null;
  work_model?: WorkModel | null;
  profile_id?: string | null;
}

export interface JobRescoreResponse {
  updated_count: number;
  profile_id: string | null;
  profile_name: string | null;
}

export interface JobSaveApplicationResponse {
  application_id: string;
  job_posting_id: string;
  status: ApplicationStatus;
  already_existed: boolean;
}

export interface CollectorStatusResponse {
  scheduler_enabled: boolean;
  interval_hours: number;
  is_running: boolean;
  last_run_at: string | null;
  next_run_at: string | null;
  last_report: JobCollectReport | null;
}

export const JOB_SOURCE_LABELS: Record<JobSource, string> = {
  GUPY: "Gupy",
  LINKEDIN: "LinkedIn BR",
  INDEED: "Indeed BR",
  GLASSDOOR: "Glassdoor BR",
  PROGRAMATHOR: "Programathor",
  VAGAS_COM: "Vagas.com",
  INHIRE: "InHire",
  MANUAL_URL: "Captura Manual",
};

export const WORK_MODEL_LABELS: Record<WorkModel, string> = {
  REMOTE: "Remoto",
  HYBRID: "Híbrido",
  ONSITE: "Presencial",
  UNSPECIFIED: "Não informado",
};

export const COLLECTABLE_SOURCES: JobSource[] = [
  "GUPY",
  "LINKEDIN",
  "INDEED",
  "GLASSDOOR",
  "PROGRAMATHOR",
  "VAGAS_COM",
  "INHIRE",
];

export const SENIORITY_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "Estagio/Trainee", label: "Estágio / Trainee" },
  { value: "Junior", label: "Júnior" },
  { value: "Pleno", label: "Pleno" },
  { value: "Senior", label: "Sênior" },
  { value: "Especialista/Lead", label: "Especialista / Lead" },
];

export type JobSavedFilter = "all" | "unsaved" | "saved";

export type JobSortBy = "score_desc" | "recent_desc" | "company_asc";

export const BRAZIL_STATE_OPTIONS: Array<{ value: string; label: string }> = [
  { value: "AC", label: "AC — Acre" },
  { value: "AL", label: "AL — Alagoas" },
  { value: "AP", label: "AP — Amapá" },
  { value: "AM", label: "AM — Amazonas" },
  { value: "BA", label: "BA — Bahia" },
  { value: "CE", label: "CE — Ceará" },
  { value: "DF", label: "DF — Distrito Federal" },
  { value: "ES", label: "ES — Espírito Santo" },
  { value: "GO", label: "GO — Goiás" },
  { value: "MA", label: "MA — Maranhão" },
  { value: "MT", label: "MT — Mato Grosso" },
  { value: "MS", label: "MS — Mato Grosso do Sul" },
  { value: "MG", label: "MG — Minas Gerais" },
  { value: "PA", label: "PA — Pará" },
  { value: "PB", label: "PB — Paraíba" },
  { value: "PR", label: "PR — Paraná" },
  { value: "PE", label: "PE — Pernambuco" },
  { value: "PI", label: "PI — Piauí" },
  { value: "RJ", label: "RJ — Rio de Janeiro" },
  { value: "RN", label: "RN — Rio Grande do Norte" },
  { value: "RS", label: "RS — Rio Grande do Sul" },
  { value: "RO", label: "RO — Rondônia" },
  { value: "RR", label: "RR — Roraima" },
  { value: "SC", label: "SC — Santa Catarina" },
  { value: "SP", label: "SP — São Paulo" },
  { value: "SE", label: "SE — Sergipe" },
  { value: "TO", label: "TO — Tocantins" },
];

export const JOB_POSTED_DAYS_OPTIONS: Array<{ value: number; label: string }> = [
  { value: 1, label: "Últimas 24 horas" },
  { value: 3, label: "Últimos 3 dias" },
  { value: 7, label: "Últimos 7 dias" },
  { value: 15, label: "Últimos 15 dias" },
  { value: 30, label: "Últimos 30 dias" },
];

export const JOB_SAVED_FILTER_OPTIONS: Array<{ value: JobSavedFilter; label: string }> = [
  { value: "all", label: "Todas as vagas" },
  { value: "unsaved", label: "Ainda não salvas no Kanban" },
  { value: "saved", label: "Já salvas no Kanban" },
];

export const JOB_SORT_OPTIONS: Array<{ value: JobSortBy; label: string }> = [
  { value: "score_desc", label: "Maior Score ATS" },
  { value: "recent_desc", label: "Mais recentes" },
  { value: "company_asc", label: "Empresa (A–Z)" },
];

export function formatSeniorityLabel(seniority: string | null | undefined): string {
  if (!seniority) {
    return "Não informada";
  }
  const found = SENIORITY_OPTIONS.find((item) => item.value === seniority);
  return found ? found.label : seniority;
}
