export interface ExperienceItem {
  company: string;
  role: string;
  start_date: string;
  end_date: string | null;
  is_current: boolean;
  location: string | null;
  technologies: string[];
  bullets: string[];
}

export interface EducationItem {
  institution: string;
  degree: string;
  field: string;
  start_date: string | null;
  end_date: string | null;
}

export interface SkillsGroup {
  languages: string[];
  frameworks: string[];
  databases: string[];
  devops: string[];
  tools: string[];
  soft_skills: string[];
  languages_spoken: string[];
}

export interface ProjectItem {
  name: string;
  role: string | null;
  url: string | null;
  technologies: string[];
  description: string;
  highlights: string[];
}

export interface CertificationItem {
  name: string;
  issuer: string;
  issue_date: string | null;
  credential_url: string | null;
}

export interface MasterProfilePayload {
  profile_name: string;
  target_role: string | null;
  is_default: boolean;
  full_name: string;
  email: string;
  phone: string;
  location: string;
  linkedin_url: string | null;
  github_url: string | null;
  portfolio_url: string | null;
  base_summary: string;
  experiences: ExperienceItem[];
  education: EducationItem[];
  skills: SkillsGroup;
  projects: ProjectItem[];
  certifications: CertificationItem[];
}

export interface MasterProfileRead extends MasterProfilePayload {
  id: string;
  created_at: string;
  updated_at: string;
}

export interface MasterProfileImportPreview {
  profile_draft: MasterProfilePayload;
  raw_text_preview: string;
  warnings: string[];
  detected_sections: string[];
}

export interface MasterProfileBackupBundle {
  schema_version: 1;
  exported_at: string;
  profiles: MasterProfilePayload[];
}

export interface MasterProfileImportJsonResult {
  imported_count: number;
  profiles: MasterProfileRead[];
  renamed_profiles: string[];
}

export function createEmptySkillsGroup(): SkillsGroup {
  return {
    languages: [],
    frameworks: [],
    databases: [],
    devops: [],
    tools: [],
    soft_skills: [],
    languages_spoken: [],
  };
}

export function createEmptyMasterProfilePayload(
  profileName = "",
): MasterProfilePayload {
  return {
    profile_name: profileName,
    target_role: null,
    is_default: false,
    full_name: "",
    email: "",
    phone: "",
    location: "",
    linkedin_url: null,
    github_url: null,
    portfolio_url: null,
    base_summary: "",
    experiences: [],
    education: [],
    skills: createEmptySkillsGroup(),
    projects: [],
    certifications: [],
  };
}
