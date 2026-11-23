import type {
  CertificationItem,
  EducationItem,
  ExperienceItem,
  ProjectItem,
  SkillsGroup,
} from "./masterProfile";

export type TailorTone = "objetivo" | "tecnico" | "executivo";
export type TailorLanguage = "pt-BR" | "en";
export type ResumeTemplateStyle = "classic" | "compact" | "modern";
export type SkillCategoryKey = keyof SkillsGroup;

export const RESUME_TEMPLATE_STYLES: {
  value: ResumeTemplateStyle;
  label: string;
  description: string;
}[] = [
  {
    value: "classic",
    label: "Clássico",
    description: "Layout tradicional e equilibrado com cabeçalho centralizado",
  },
  {
    value: "compact",
    label: "Compacto (1 pág.)",
    description: "Espaçamento enxuto para caber em 1 página mantendo leitura ATS",
  },
  {
    value: "modern",
    label: "Moderno Sóbrio",
    description: "Cabeçalho à esquerda com faixa discreta em azul-ardósia",
  },
];

export const SKILL_CATEGORY_OPTIONS: {
  key: SkillCategoryKey;
  label: string;
  placeholder: string;
}[] = [
  {
    key: "languages",
    label: "Linguagens e Conhecimentos Base",
    placeholder: "Ex.: Python, SQL, VBA, TypeScript",
  },
  {
    key: "frameworks",
    label: "Frameworks, Métodos e Pacotes",
    placeholder: "Ex.: FastAPI, React, Pacote Office",
  },
  {
    key: "databases",
    label: "Bancos de Dados e Dados",
    placeholder: "Ex.: PostgreSQL, BigQuery, SQL Server",
  },
  {
    key: "devops",
    label: "Cloud e Infraestrutura",
    placeholder: "Ex.: Docker, AWS, Linux",
  },
  {
    key: "tools",
    label: "Ferramentas e Processos",
    placeholder: "Ex.: Git, Power BI, Excel, Gestão de Projetos",
  },
  {
    key: "soft_skills",
    label: "Competências Comportamentais",
    placeholder: "Ex.: Comunicação, Liderança, Atendimento",
  },
  {
    key: "languages_spoken",
    label: "Idiomas",
    placeholder: "Ex.: Português (Nativo), Inglês (Avançado)",
  },
];

export interface TailoredAtsBreakdown {
  hard_skills_score: number;
  title_match_score: number;
  domain_keywords_score: number;
  structure_score: number;
  recommendations: string[];
}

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
  target_language?: TailorLanguage;
  template_style?: ResumeTemplateStyle;
}

export interface TailorGenerateRequest {
  job_posting_id?: string | null;
  application_id?: string | null;
  master_profile_id?: string | null;
  target_language: TailorLanguage;
  tone: TailorTone;
  template_style?: ResumeTemplateStyle;
  additional_instructions?: string | null;
}

export interface TailorOptimizeAtsRequest {
  focus_instructions?: string | null;
  preserve_manual_edits?: boolean;
}

export interface TailorPromoteSkillRequest {
  skill: string;
  category: SkillCategoryKey;
  sync_to_master_profile: boolean;
  confirmed_real_experience: boolean;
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
  ats_breakdown_after?: TailoredAtsBreakdown;
  can_restore_ai_version?: boolean;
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
  priority_mode?: string;
  execution_queue?: string[];
  providers: LLMProviderStatusItem[];
}
