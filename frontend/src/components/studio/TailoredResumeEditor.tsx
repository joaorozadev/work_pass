import { useEffect, useId, useMemo, useState, type ReactNode } from "react";
import {
  ArrowDown,
  ArrowUp,
  Award,
  Briefcase,
  ChevronDown,
  ChevronRight,
  Eye,
  EyeOff,
  FileText,
  FolderGit2,
  GraduationCap,
  Lock,
  Plus,
  Trash2,
  User,
  Wrench,
  X,
} from "lucide-react";
import type {
  CertificationItem,
  EducationItem,
  ExperienceItem,
  MasterProfileRead,
  ProjectItem,
} from "../../types/masterProfile";
import {
  SKILL_CATEGORY_OPTIONS,
  type SkillCategoryKey,
  type TailoredContent,
} from "../../types/tailoredResume";

interface TailoredResumeEditorProps {
  resumeId?: string;
  content: TailoredContent;
  masterProfile?: MasterProfileRead | null;
  onChange: (next: TailoredContent) => void;
}

type EditorSectionId = "contact" | "headline_summary" | "skills" | "experiences" | "extras";

function moveArrayItem<T>(items: T[], index: number, direction: -1 | 1): T[] {
  const target = index + direction;
  if (target < 0 || target >= items.length) {
    return items;
  }
  const next = [...items];
  const [moved] = next.splice(index, 1);
  next.splice(target, 0, moved);
  return next;
}

function removeArrayItem<T>(items: T[], index: number): T[] {
  return items.filter((_, idx) => idx !== index);
}

function getExperienceKey(exp: ExperienceItem): string {
  return `${exp.company.trim().toLowerCase()}::${exp.role.trim().toLowerCase()}::${exp.start_date.trim().toLowerCase()}`;
}

function getProjectKey(proj: ProjectItem): string {
  return proj.name.trim().toLowerCase();
}

function getEducationKey(edu: EducationItem): string {
  return `${edu.institution.trim().toLowerCase()}::${edu.degree.trim().toLowerCase()}::${(edu.start_date ?? "").trim().toLowerCase()}`;
}

function getCertificationKey(cert: CertificationItem): string {
  return `${cert.name.trim().toLowerCase()}::${cert.issuer.trim().toLowerCase()}`;
}

interface AccordionSectionProps {
  id: EditorSectionId;
  title: string;
  badge: string;
  icon: ReactNode;
  isOpen: boolean;
  onToggle: (id: EditorSectionId) => void;
  children: ReactNode;
}

function AccordionSection({
  id,
  title,
  badge,
  icon,
  isOpen,
  onToggle,
  children,
}: AccordionSectionProps) {
  const panelId = `studio-editor-section-${id}`;
  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white">
      <button
        type="button"
        aria-expanded={isOpen}
        aria-controls={panelId}
        onClick={() => onToggle(id)}
        className="flex w-full items-center justify-between gap-3 bg-slate-50/80 px-4 py-3 text-left transition hover:bg-slate-100/80"
      >
        <span className="flex items-center gap-2 text-xs font-semibold text-slate-900">
          <span className="text-slate-600">{icon}</span>
          <span>{title}</span>
        </span>
        <span className="flex items-center gap-2">
          <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-600">
            {badge}
          </span>
          {isOpen ? (
            <ChevronDown className="h-4 w-4 text-slate-500" />
          ) : (
            <ChevronRight className="h-4 w-4 text-slate-500" />
          )}
        </span>
      </button>
      {isOpen && (
        <div id={panelId} className="border-t border-slate-200 p-4">
          {children}
        </div>
      )}
    </div>
  );
}

interface SkillBucketTagsProps {
  label: string;
  hint?: string;
  placeholder: string;
  values: string[];
  onChange: (nextValues: string[]) => void;
}

function SkillBucketTags({
  label,
  hint,
  placeholder,
  values,
  onChange,
}: SkillBucketTagsProps) {
  const [draft, setDraft] = useState("");
  const inputId = useId();

  function handleAdd() {
    const parts = draft
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);
    if (parts.length === 0) {
      setDraft("");
      return;
    }
    const existing = new Set(values.map((item) => item.toLowerCase()));
    const appended: string[] = [];
    for (const part of parts) {
      if (!existing.has(part.toLowerCase())) {
        existing.add(part.toLowerCase());
        appended.push(part);
      }
    }
    if (appended.length > 0) {
      onChange([...values, ...appended]);
    }
    setDraft("");
  }

  function handleRemove(skillToRemove: string) {
    onChange(values.filter((item) => item !== skillToRemove));
  }

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <label htmlFor={inputId} className="text-xs font-semibold text-slate-800">
          {label} ({values.length})
        </label>
        {hint && <span className="text-[11px] text-slate-500">{hint}</span>}
      </div>

      {values.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {values.map((skill) => (
            <span
              key={skill}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-800"
            >
              <span>{skill}</span>
              <button
                type="button"
                aria-label={`Remover ${skill} de ${label}`}
                onClick={() => handleRemove(skill)}
                className="text-slate-500 hover:text-rose-600"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}

      <div className="flex gap-2">
        <input
          id={inputId}
          type="text"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" || event.key === ",") {
              event.preventDefault();
              handleAdd();
            }
          }}
          placeholder={placeholder}
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
        />
        <button
          type="button"
          onClick={handleAdd}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Adicionar</span>
        </button>
      </div>
    </div>
  );
}

export function TailoredResumeEditor({
  resumeId,
  content,
  masterProfile = null,
  onChange,
}: TailoredResumeEditorProps) {
  const [openSections, setOpenSections] = useState<Record<EditorSectionId, boolean>>({
    contact: false,
    headline_summary: true,
    skills: false,
    experiences: true,
    extras: false,
  });

  const [sessionHiddenExps, setSessionHiddenExps] = useState<ExperienceItem[]>([]);
  const [sessionHiddenProjects, setSessionHiddenProjects] = useState<ProjectItem[]>([]);
  const [sessionHiddenEducation, setSessionHiddenEducation] = useState<EducationItem[]>([]);
  const [sessionHiddenCerts, setSessionHiddenCerts] = useState<CertificationItem[]>([]);

  useEffect(() => {
    setSessionHiddenExps([]);
    setSessionHiddenProjects([]);
    setSessionHiddenEducation([]);
    setSessionHiddenCerts([]);
  }, [resumeId]);

  function toggleSection(sectionId: EditorSectionId) {
    setOpenSections((prev) => ({ ...prev, [sectionId]: !prev[sectionId] }));
  }

  function setAllSections(open: boolean) {
    setOpenSections({
      contact: open,
      headline_summary: open,
      skills: open,
      experiences: open,
      extras: open,
    });
  }

  const allExpanded = Object.values(openSections).every(Boolean);

  // Calcula itens ocultados nesta vaga comparando com Perfil Mestre + ocultacoes na sessao
  const recoverableExperiences = useMemo(() => {
    const activeKeys = new Set(content.experiences.map(getExperienceKey));
    const pool = [...sessionHiddenExps, ...(masterProfile?.experiences ?? [])];
    const seen = new Set<string>();
    const result: ExperienceItem[] = [];
    for (const item of pool) {
      const key = getExperienceKey(item);
      if (!activeKeys.has(key) && !seen.has(key)) {
        seen.add(key);
        result.push(item);
      }
    }
    return result;
  }, [content.experiences, masterProfile, sessionHiddenExps]);

  const recoverableProjects = useMemo(() => {
    const activeKeys = new Set(content.projects.map(getProjectKey));
    const pool = [...sessionHiddenProjects, ...(masterProfile?.projects ?? [])];
    const seen = new Set<string>();
    const result: ProjectItem[] = [];
    for (const item of pool) {
      const key = getProjectKey(item);
      if (!activeKeys.has(key) && !seen.has(key)) {
        seen.add(key);
        result.push(item);
      }
    }
    return result;
  }, [content.projects, masterProfile, sessionHiddenProjects]);

  const recoverableEducation = useMemo(() => {
    const activeKeys = new Set(content.education.map(getEducationKey));
    const pool = [...sessionHiddenEducation, ...(masterProfile?.education ?? [])];
    const seen = new Set<string>();
    const result: EducationItem[] = [];
    for (const item of pool) {
      const key = getEducationKey(item);
      if (!activeKeys.has(key) && !seen.has(key)) {
        seen.add(key);
        result.push(item);
      }
    }
    return result;
  }, [content.education, masterProfile, sessionHiddenEducation]);

  const recoverableCerts = useMemo(() => {
    const activeKeys = new Set(content.certifications.map(getCertificationKey));
    const pool = [...sessionHiddenCerts, ...(masterProfile?.certifications ?? [])];
    const seen = new Set<string>();
    const result: CertificationItem[] = [];
    for (const item of pool) {
      const key = getCertificationKey(item);
      if (!activeKeys.has(key) && !seen.has(key)) {
        seen.add(key);
        result.push(item);
      }
    }
    return result;
  }, [content.certifications, masterProfile, sessionHiddenCerts]);

  // Handlers de Experiências
  function hideExperience(expIdx: number) {
    const target = content.experiences[expIdx];
    if (target) {
      setSessionHiddenExps((prev) => [target, ...prev]);
    }
    onChange({
      ...content,
      experiences: removeArrayItem(content.experiences, expIdx),
    });
  }

  function restoreExperience(exp: ExperienceItem) {
    setSessionHiddenExps((prev) =>
      prev.filter((item) => getExperienceKey(item) !== getExperienceKey(exp)),
    );
    onChange({
      ...content,
      experiences: [...content.experiences, exp],
    });
  }

  function updateExperienceBullet(expIdx: number, bulletIdx: number, value: string) {
    const nextExperiences = content.experiences.map((exp, idx) => {
      if (idx !== expIdx) {
        return exp;
      }
      const nextBullets = exp.bullets.map((b, bIdx) => (bIdx === bulletIdx ? value : b));
      return { ...exp, bullets: nextBullets };
    });
    onChange({ ...content, experiences: nextExperiences });
  }

  function moveExperienceBullet(expIdx: number, bulletIdx: number, direction: -1 | 1) {
    const exp = content.experiences[expIdx];
    if (!exp) {
      return;
    }
    const nextBullets = moveArrayItem(exp.bullets, bulletIdx, direction);
    const nextExperiences = content.experiences.map((entry, idx) =>
      idx === expIdx ? { ...entry, bullets: nextBullets } : entry,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  function addExperienceBullet(expIdx: number) {
    const nextExperiences = content.experiences.map((exp, idx) =>
      idx === expIdx ? { ...exp, bullets: [...exp.bullets, ""] } : exp,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  function removeExperienceBullet(expIdx: number, bulletIdx: number) {
    const nextExperiences = content.experiences.map((exp, idx) =>
      idx === expIdx ? { ...exp, bullets: removeArrayItem(exp.bullets, bulletIdx) } : exp,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  function removeExperienceTechnology(expIdx: number, techToRemove: string) {
    const nextExperiences = content.experiences.map((exp, idx) =>
      idx === expIdx
        ? { ...exp, technologies: exp.technologies.filter((t) => t !== techToRemove) }
        : exp,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  // Handlers de Skills
  function updateSkillBucket(key: SkillCategoryKey, nextValues: string[]) {
    onChange({
      ...content,
      skills: {
        ...content.skills,
        [key]: nextValues,
      },
    });
  }

  // Handlers de Projetos
  function updateProject(projIdx: number, patch: Partial<ProjectItem>) {
    onChange({
      ...content,
      projects: content.projects.map((proj, idx) =>
        idx === projIdx ? { ...proj, ...patch } : proj,
      ),
    });
  }

  function hideProject(projIdx: number) {
    const target = content.projects[projIdx];
    if (target) {
      setSessionHiddenProjects((prev) => [target, ...prev]);
    }
    onChange({
      ...content,
      projects: removeArrayItem(content.projects, projIdx),
    });
  }

  function restoreProject(proj: ProjectItem) {
    setSessionHiddenProjects((prev) =>
      prev.filter((item) => getProjectKey(item) !== getProjectKey(proj)),
    );
    onChange({
      ...content,
      projects: [...content.projects, proj],
    });
  }

  // Handlers de Formação e Certificações
  function hideEducation(eduIdx: number) {
    const target = content.education[eduIdx];
    if (target) {
      setSessionHiddenEducation((prev) => [target, ...prev]);
    }
    onChange({
      ...content,
      education: removeArrayItem(content.education, eduIdx),
    });
  }

  function restoreEducation(edu: EducationItem) {
    setSessionHiddenEducation((prev) =>
      prev.filter((item) => getEducationKey(item) !== getEducationKey(edu)),
    );
    onChange({
      ...content,
      education: [...content.education, edu],
    });
  }

  function hideCertification(certIdx: number) {
    const target = content.certifications[certIdx];
    if (target) {
      setSessionHiddenCerts((prev) => [target, ...prev]);
    }
    onChange({
      ...content,
      certifications: removeArrayItem(content.certifications, certIdx),
    });
  }

  function restoreCertification(cert: CertificationItem) {
    setSessionHiddenCerts((prev) =>
      prev.filter((item) => getCertificationKey(item) !== getCertificationKey(cert)),
    );
    onChange({
      ...content,
      certifications: [...content.certifications, cert],
    });
  }

  const totalCategorizedSkills = SKILL_CATEGORY_OPTIONS.reduce(
    (sum, cat) => sum + (content.skills?.[cat.key]?.length ?? 0),
    0,
  );
  const summaryCharCount = content.summary.length;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <p className="text-[11px] text-slate-500">
          Edite apenas o necessário para esta vaga. Alterações aqui valem somente para esta versão.
        </p>
        <button
          type="button"
          onClick={() => setAllSections(!allExpanded)}
          className="shrink-0 text-[11px] font-medium text-slate-600 underline-offset-2 hover:text-slate-900 hover:underline"
        >
          {allExpanded ? "Recolher seções" : "Expandir todas"}
        </button>
      </div>

      {/* Seção 1: Cabeçalho e Contato */}
      <AccordionSection
        id="contact"
        title="1. Cabeçalho e Contato"
        badge={content.full_name || "Sem nome"}
        icon={<User className="h-4 w-4" />}
        isOpen={openSections.contact}
        onToggle={toggleSection}
      >
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <label
              htmlFor="editor-full-name"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Nome completo *
            </label>
            <input
              id="editor-full-name"
              type="text"
              required
              maxLength={200}
              value={content.full_name}
              onChange={(event) => onChange({ ...content, full_name: event.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
            {!content.full_name.trim() && (
              <p className="mt-1 text-[11px] text-rose-600">
                Informe o nome completo para salvar o currículo.
              </p>
            )}
          </div>

          <div>
            <label htmlFor="editor-email" className="mb-1 block text-xs font-medium text-slate-700">
              E-mail *
            </label>
            <input
              id="editor-email"
              type="email"
              required
              maxLength={255}
              value={content.email}
              onChange={(event) => onChange({ ...content, email: event.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="editor-phone" className="mb-1 block text-xs font-medium text-slate-700">
              Telefone / WhatsApp *
            </label>
            <input
              id="editor-phone"
              type="text"
              required
              maxLength={60}
              value={content.phone}
              onChange={(event) => onChange({ ...content, phone: event.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="editor-location"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Localização (Cidade / Estado) *
            </label>
            <input
              id="editor-location"
              type="text"
              required
              maxLength={160}
              value={content.location}
              onChange={(event) => onChange({ ...content, location: event.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="editor-linkedin"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              LinkedIn
            </label>
            <input
              id="editor-linkedin"
              type="text"
              maxLength={500}
              value={content.linkedin_url ?? ""}
              onChange={(event) =>
                onChange({ ...content, linkedin_url: event.target.value || null })
              }
              placeholder="https://linkedin.com/in/..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="editor-github"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              GitHub
            </label>
            <input
              id="editor-github"
              type="text"
              maxLength={500}
              value={content.github_url ?? ""}
              onChange={(event) =>
                onChange({ ...content, github_url: event.target.value || null })
              }
              placeholder="https://github.com/..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="editor-portfolio"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Portfólio / Site
            </label>
            <input
              id="editor-portfolio"
              type="text"
              maxLength={500}
              value={content.portfolio_url ?? ""}
              onChange={(event) =>
                onChange({ ...content, portfolio_url: event.target.value || null })
              }
              placeholder="https://..."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>
        </div>
      </AccordionSection>

      {/* Seção 2: Título (Headline) e Resumo Profissional */}
      <AccordionSection
        id="headline_summary"
        title="2. Título (Headline) e Resumo Profissional"
        badge={`${summaryCharCount} caracteres`}
        icon={<FileText className="h-4 w-4" />}
        isOpen={openSections.headline_summary}
        onToggle={toggleSection}
      >
        <div className="space-y-4">
          <div>
            <div className="mb-1 flex items-center justify-between gap-2">
              <label htmlFor="editor-headline" className="text-xs font-semibold text-slate-800">
                Título / Posicionamento (Headline ATS)
              </label>
              <span className="text-[11px] text-slate-500 tabular-nums">
                {content.headline.length}/200
              </span>
            </div>
            <input
              id="editor-headline"
              type="text"
              maxLength={200}
              value={content.headline}
              onChange={(event) => onChange({ ...content, headline: event.target.value })}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between gap-2">
              <label htmlFor="editor-summary" className="text-xs font-semibold text-slate-800">
                Resumo Profissional Adaptado
              </label>
              <span
                className={`text-[11px] tabular-nums ${
                  summaryCharCount > 900 ? "text-amber-700" : "text-slate-500"
                }`}
              >
                {summaryCharCount}/4000 caracteres
              </span>
            </div>
            <textarea
              id="editor-summary"
              rows={4}
              maxLength={4000}
              value={content.summary}
              onChange={(event) => onChange({ ...content, summary: event.target.value })}
              className="w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed text-slate-900 focus:border-slate-500 focus:outline-none"
            />
            <p className="mt-1 text-[11px] text-slate-500">
              Ideal para leitura rápida por recrutadores e ATS: entre 250 e 700 caracteres.
            </p>
          </div>
        </div>
      </AccordionSection>

      {/* Seção 3: Competências em Destaque + Todas as Categorias */}
      <AccordionSection
        id="skills"
        title="3. Competências em Destaque e Categorias"
        badge={`${content.highlighted_skills.length} destaque • ${totalCategorizedSkills} categorizadas`}
        icon={<Wrench className="h-4 w-4" />}
        isOpen={openSections.skills}
        onToggle={toggleSection}
      >
        <div className="space-y-5">
          <div className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5">
            <SkillBucketTags
              label="Competências em Destaque no Topo"
              hint="Mantenha apenas competências reais do seu histórico"
              placeholder="Adicionar competência comprovada (ex.: Excel, Python, Power BI)"
              values={content.highlighted_skills}
              onChange={(next) => onChange({ ...content, highlighted_skills: next })}
            />
          </div>

          <div className="space-y-4">
            <p className="text-xs font-semibold text-slate-800">
              Competências por Categoria do Currículo
            </p>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {SKILL_CATEGORY_OPTIONS.map((category) => (
                <div
                  key={category.key}
                  className="rounded-lg border border-slate-200 bg-white p-3"
                >
                  <SkillBucketTags
                    label={category.label}
                    placeholder={category.placeholder}
                    values={content.skills?.[category.key] ?? []}
                    onChange={(next) => updateSkillBucket(category.key, next)}
                  />
                </div>
              ))}
            </div>
          </div>
        </div>
      </AccordionSection>

      {/* Seção 4: Experiências Profissionais */}
      <AccordionSection
        id="experiences"
        title="4. Experiências Profissionais"
        badge={`${content.experiences.length} visível(is)`}
        icon={<Briefcase className="h-4 w-4" />}
        isOpen={openSections.experiences}
        onToggle={toggleSection}
      >
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[11px] text-slate-600">
              Reordene ou oculte experiências menos relevantes para enxugar o currículo sem apagar do
              seu perfil.
            </p>
            <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
              <Lock className="h-3 w-3" />
              <span>Empresa, cargo e datas bloqueados ao Perfil Mestre</span>
            </span>
          </div>

          {content.experiences.length === 0 ? (
            <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-4 text-center text-xs text-slate-500">
              Nenhuma experiência visível nesta versão. Reexiba abaixo ou adicione no Perfil Mestre.
            </div>
          ) : (
            content.experiences.map((exp, expIdx) => {
              const period = `${exp.start_date} — ${exp.is_current ? "Atual" : (exp.end_date ?? "")}`;
              const expKey = `${getExperienceKey(exp)}-${expIdx}`;
              return (
                <div
                  key={expKey}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5"
                >
                  <div className="mb-2.5 flex flex-wrap items-start justify-between gap-2 border-b border-slate-200/80 pb-2.5">
                    <div>
                      <p className="text-xs font-semibold text-slate-900">{exp.role}</p>
                      <p className="text-[11px] text-slate-600">
                        {exp.company} • {period}
                        {exp.location ? ` • ${exp.location}` : ""}
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        disabled={expIdx === 0}
                        aria-label={`Mover experiência ${exp.role} para cima`}
                        title="Mover experiência para cima"
                        onClick={() =>
                          onChange({
                            ...content,
                            experiences: moveArrayItem(content.experiences, expIdx, -1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        disabled={expIdx === content.experiences.length - 1}
                        aria-label={`Mover experiência ${exp.role} para baixo`}
                        title="Mover experiência para baixo"
                        onClick={() =>
                          onChange({
                            ...content,
                            experiences: moveArrayItem(content.experiences, expIdx, 1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => addExperienceBullet(expIdx)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Plus className="h-3 w-3" />
                        <span>Novo tópico</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => hideExperience(expIdx)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-amber-300 hover:bg-amber-50 hover:text-amber-900"
                      >
                        <EyeOff className="h-3 w-3" />
                        <span>Ocultar nesta vaga</span>
                      </button>
                    </div>
                  </div>

                  {exp.technologies.length > 0 && (
                    <div className="mb-2.5 flex flex-wrap items-center gap-1.5">
                      <span className="text-[10px] font-medium uppercase text-slate-500">
                        Competências:
                      </span>
                      {exp.technologies.map((tech) => (
                        <span
                          key={tech}
                          className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[11px] text-slate-700"
                        >
                          <span>{tech}</span>
                          <button
                            type="button"
                            aria-label={`Ocultar ${tech} desta experiência`}
                            onClick={() => removeExperienceTechnology(expIdx, tech)}
                            className="text-slate-400 hover:text-rose-600"
                          >
                            <X className="h-2.5 w-2.5" />
                          </button>
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="space-y-2">
                    {exp.bullets.map((bullet, bulletIdx) => (
                      <div key={bulletIdx} className="flex items-start gap-2">
                        <div className="flex flex-col gap-1 pt-1">
                          <button
                            type="button"
                            disabled={bulletIdx === 0}
                            aria-label="Mover tópico para cima"
                            onClick={() => moveExperienceBullet(expIdx, bulletIdx, -1)}
                            className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                          >
                            <ArrowUp className="h-3 w-3" />
                          </button>
                          <button
                            type="button"
                            disabled={bulletIdx === exp.bullets.length - 1}
                            aria-label="Mover tópico para baixo"
                            onClick={() => moveExperienceBullet(expIdx, bulletIdx, 1)}
                            className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                          >
                            <ArrowDown className="h-3 w-3" />
                          </button>
                        </div>
                        <textarea
                          rows={2}
                          aria-label={`Tópico ${bulletIdx + 1} de ${exp.role}`}
                          value={bullet}
                          onChange={(event) =>
                            updateExperienceBullet(expIdx, bulletIdx, event.target.value)
                          }
                          className="flex-1 rounded-lg border border-slate-300 bg-white p-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          aria-label="Remover tópico"
                          onClick={() => removeExperienceBullet(expIdx, bulletIdx)}
                          className="mt-1 rounded border border-slate-200 bg-white p-1.5 text-slate-500 hover:border-rose-200 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })
          )}

          {recoverableExperiences.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="mb-2 text-[11px] font-semibold text-slate-700">
                Experiências ocultadas nesta vaga ({recoverableExperiences.length})
              </p>
              <div className="flex flex-wrap gap-1.5">
                {recoverableExperiences.map((exp) => (
                  <button
                    key={getExperienceKey(exp)}
                    type="button"
                    onClick={() => restoreExperience(exp)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                  >
                    <Eye className="h-3 w-3 text-slate-500" />
                    <span>
                      Reexibir: {exp.role} ({exp.company})
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </AccordionSection>

      {/* Seção 5: Projetos, Formação Acadêmica e Certificações */}
      <AccordionSection
        id="extras"
        title="5. Projetos, Formação e Certificações"
        badge={`${content.projects.length} proj. • ${content.education.length} form. • ${content.certifications.length} cert.`}
        icon={<GraduationCap className="h-4 w-4" />}
        isOpen={openSections.extras}
        onToggle={toggleSection}
      >
        <div className="space-y-5">
          {/* Projetos */}
          <div className="space-y-2.5">
            <div className="flex items-center gap-1.5">
              <FolderGit2 className="h-3.5 w-3.5 text-slate-600" />
              <h4 className="text-xs font-semibold text-slate-900">
                Projetos Relevantes ({content.projects.length})
              </h4>
            </div>

            {content.projects.length === 0 ? (
              <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-500">
                Nenhum projeto visível nesta versão.
              </p>
            ) : (
              content.projects.map((proj, projIdx) => (
                <div
                  key={`${getProjectKey(proj)}-${projIdx}`}
                  className="space-y-2.5 rounded-lg border border-slate-200 bg-slate-50/70 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-2">
                    <div>
                      <p className="text-xs font-semibold text-slate-900">{proj.name}</p>
                      {proj.url && <p className="text-[11px] text-slate-500">{proj.url}</p>}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={projIdx === 0}
                        aria-label={`Mover projeto ${proj.name} para cima`}
                        onClick={() =>
                          onChange({
                            ...content,
                            projects: moveArrayItem(content.projects, projIdx, -1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        disabled={projIdx === content.projects.length - 1}
                        aria-label={`Mover projeto ${proj.name} para baixo`}
                        onClick={() =>
                          onChange({
                            ...content,
                            projects: moveArrayItem(content.projects, projIdx, 1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => hideProject(projIdx)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-amber-300 hover:bg-amber-50 hover:text-amber-900"
                      >
                        <EyeOff className="h-3 w-3" />
                        <span>Ocultar</span>
                      </button>
                    </div>
                  </div>

                  <div>
                    <label
                      htmlFor={`proj-role-${projIdx}`}
                      className="mb-1 block text-[11px] font-medium text-slate-700"
                    >
                      Atuação no projeto
                    </label>
                    <input
                      id={`proj-role-${projIdx}`}
                      type="text"
                      maxLength={120}
                      value={proj.role ?? ""}
                      onChange={(event) =>
                        updateProject(projIdx, { role: event.target.value || null })
                      }
                      placeholder="Ex.: Autor / Líder técnico / Analista"
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor={`proj-desc-${projIdx}`}
                      className="mb-1 block text-[11px] font-medium text-slate-700"
                    >
                      Descrição do projeto
                    </label>
                    <textarea
                      id={`proj-desc-${projIdx}`}
                      rows={2}
                      value={proj.description}
                      onChange={(event) =>
                        updateProject(projIdx, { description: event.target.value })
                      }
                      className="w-full rounded-lg border border-slate-300 bg-white p-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-medium text-slate-700">
                        Destaques / Tópicos ({proj.highlights.length})
                      </span>
                      <button
                        type="button"
                        onClick={() =>
                          updateProject(projIdx, { highlights: [...proj.highlights, ""] })
                        }
                        className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Plus className="h-3 w-3" />
                        <span>Novo destaque</span>
                      </button>
                    </div>
                    {proj.highlights.map((highlight, hIdx) => (
                      <div key={hIdx} className="flex items-center gap-1.5">
                        <input
                          type="text"
                          aria-label={`Destaque ${hIdx + 1} de ${proj.name}`}
                          value={highlight}
                          onChange={(event) => {
                            const nextHighlights = proj.highlights.map((h, i) =>
                              i === hIdx ? event.target.value : h,
                            );
                            updateProject(projIdx, { highlights: nextHighlights });
                          }}
                          className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          aria-label="Remover destaque"
                          onClick={() =>
                            updateProject(projIdx, {
                              highlights: removeArrayItem(proj.highlights, hIdx),
                            })
                          }
                          className="rounded border border-slate-200 bg-white p-1.5 text-slate-500 hover:text-rose-600"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ))}
                  </div>
                </div>
              ))
            )}

            {recoverableProjects.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {recoverableProjects.map((proj) => (
                  <button
                    key={getProjectKey(proj)}
                    type="button"
                    onClick={() => restoreProject(proj)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Eye className="h-3 w-3 text-slate-500" />
                    <span>Reexibir projeto: {proj.name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Formação Acadêmica */}
          <div className="space-y-2.5 border-t border-slate-200 pt-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <GraduationCap className="h-3.5 w-3.5 text-slate-600" />
                <h4 className="text-xs font-semibold text-slate-900">
                  Formação Acadêmica ({content.education.length})
                </h4>
              </div>
              <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Lock className="h-3 w-3" />
                <span>Instituição, grau e datas do Perfil Mestre</span>
              </span>
            </div>

            {content.education.length === 0 ? (
              <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-500">
                Nenhuma formação visível nesta versão.
              </p>
            ) : (
              content.education.map((edu, eduIdx) => (
                <div
                  key={`${getEducationKey(edu)}-${eduIdx}`}
                  className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="text-xs font-semibold text-slate-900">
                        {edu.degree} — {edu.institution}
                      </p>
                      {(edu.start_date || edu.end_date) && (
                        <p className="text-[11px] text-slate-500">
                          {[edu.start_date, edu.end_date].filter(Boolean).join(" — ")}
                        </p>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={eduIdx === 0}
                        aria-label={`Mover formação ${edu.institution} para cima`}
                        onClick={() =>
                          onChange({
                            ...content,
                            education: moveArrayItem(content.education, eduIdx, -1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        disabled={eduIdx === content.education.length - 1}
                        aria-label={`Mover formação ${edu.institution} para baixo`}
                        onClick={() =>
                          onChange({
                            ...content,
                            education: moveArrayItem(content.education, eduIdx, 1),
                          })
                        }
                        className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        onClick={() => hideEducation(eduIdx)}
                        className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-amber-300 hover:bg-amber-50 hover:text-amber-900"
                      >
                        <EyeOff className="h-3 w-3" />
                        <span>Ocultar</span>
                      </button>
                    </div>
                  </div>
                  <div>
                    <label
                      htmlFor={`edu-field-${eduIdx}`}
                      className="mb-1 block text-[11px] font-medium text-slate-700"
                    >
                      Curso / Área (ajustável para o idioma da vaga)
                    </label>
                    <input
                      id={`edu-field-${eduIdx}`}
                      type="text"
                      maxLength={160}
                      value={edu.field}
                      onChange={(event) => {
                        const nextEducation = content.education.map((item, idx) =>
                          idx === eduIdx ? { ...item, field: event.target.value } : item,
                        );
                        onChange({ ...content, education: nextEducation });
                      }}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>
                </div>
              ))
            )}

            {recoverableEducation.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {recoverableEducation.map((edu) => (
                  <button
                    key={getEducationKey(edu)}
                    type="button"
                    onClick={() => restoreEducation(edu)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Eye className="h-3 w-3 text-slate-500" />
                    <span>
                      Reexibir formação: {edu.degree} ({edu.institution})
                    </span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Certificações */}
          <div className="space-y-2.5 border-t border-slate-200 pt-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-1.5">
                <Award className="h-3.5 w-3.5 text-slate-600" />
                <h4 className="text-xs font-semibold text-slate-900">
                  Certificações e Cursos ({content.certifications.length})
                </h4>
              </div>
              <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
                <Lock className="h-3 w-3" />
                <span>Registros bloqueados ao Perfil Mestre</span>
              </span>
            </div>

            {content.certifications.length === 0 ? (
              <p className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-3 py-2.5 text-xs text-slate-500">
                Nenhuma certificação visível nesta versão.
              </p>
            ) : (
              content.certifications.map((cert, certIdx) => (
                <div
                  key={`${getCertificationKey(cert)}-${certIdx}`}
                  className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50/70 p-3"
                >
                  <div>
                    <p className="text-xs font-semibold text-slate-900">{cert.name}</p>
                    <p className="text-[11px] text-slate-600">
                      {[cert.issuer, cert.issue_date].filter(Boolean).join(" • ") ||
                        "Certificação verificada"}
                    </p>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      disabled={certIdx === 0}
                      aria-label={`Mover certificação ${cert.name} para cima`}
                      onClick={() =>
                        onChange({
                          ...content,
                          certifications: moveArrayItem(content.certifications, certIdx, -1),
                        })
                      }
                      className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                    >
                      <ArrowUp className="h-3 w-3" />
                    </button>
                    <button
                      type="button"
                      disabled={certIdx === content.certifications.length - 1}
                      aria-label={`Mover certificação ${cert.name} para baixo`}
                      onClick={() =>
                        onChange({
                          ...content,
                          certifications: moveArrayItem(content.certifications, certIdx, 1),
                        })
                      }
                      className="rounded border border-slate-300 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                    >
                      <ArrowDown className="h-3 w-3" />
                    </button>
                    <button
                      type="button"
                      onClick={() => hideCertification(certIdx)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-600 hover:border-amber-300 hover:bg-amber-50 hover:text-amber-900"
                    >
                      <EyeOff className="h-3 w-3" />
                      <span>Ocultar</span>
                    </button>
                  </div>
                </div>
              ))
            )}

            {recoverableCerts.length > 0 && (
              <div className="flex flex-wrap gap-1.5">
                {recoverableCerts.map((cert) => (
                  <button
                    key={getCertificationKey(cert)}
                    type="button"
                    onClick={() => restoreCertification(cert)}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Eye className="h-3 w-3 text-slate-500" />
                    <span>Reexibir certificação: {cert.name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </AccordionSection>
    </div>
  );
}
