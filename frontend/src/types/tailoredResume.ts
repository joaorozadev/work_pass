import type {
  CertificationItem,
  EducationItem,
  ExperienceItem,
  ProjectItem,
  SkillsGroup,
} from "./masterProfile";

export type TailorTone = "objetivo" | "tecnico" | "executivo";
export type TailorLanguage = "pt-BR" | "en";

export interface TailoredContent {
  full_name: string;
  email: string;
  phone: string;
  location: string;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  headline: string;
  summary: string;
  experiences: ExperienceItem[];
  education: EducationItem[];
  skills: SkillsGroup;
  projects: ProjectItem[];
  certifications: CertificationItem[];
  highlighted_skills: string[];
  missing_skills_acknowledged: string[];
  anti_hallucination_warnings: string[];
}

export interface TailorGenerateRequest {
  job_posting_id?: string | null;
  application_id?: string | null;
  master_profile_id?: string | null;
  target_language: TailorLanguage;
  tone: TailorTone;
  additional_instructions?: string | null;
}

export interface TailoredResumeUpdate {
  tailored_content?: TailoredContent | null;
  recruiter_pitch?: string | null;
  why_company_answer?: string | null;
  regenerate_files?: boolean;
}

export interface TailoredResumeRead {
  id: string;
  master_profile_id: string | null;
  application_id: string;
  job_posting_id: string | null;
  ats_score_before: number;
  ats_score_after: number;
  tailored_content: TailoredContent;
  recruiter_pitch: string | null;
  why_company_answer: string | null;
  pdf_path: string | null;
  docx_path: string | null;
  llm_provider_used: string;
  created_at: string;
  company_name: string;
  role_title: string;
  profile_name: string | null;
  matched_skills_after: string[];
  missing_skills_after: string[];
  html_preview: string;
}

export interface LLMProviderStatusItem {
  provider: string;
  model: string;
  configured: boolean;
  reachable: boolean | null;
  last_status: string;
  last_used_at: string | null;
  last_error: string | null;
}

export interface LLMProvidersStatusResponse {
  fallback_order: string[];
  last_provider_used: string | null;
  providers: LLMProviderStatusItem[];
}
