import { useState, type FormEvent } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  FileCheck2,
  Loader2,
  Plus,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  X,
} from "lucide-react";
import type { ApplicationDetailRead } from "../../types/application";
import type { JobPostingRead } from "../../types/jobPosting";
import type { MasterProfileRead } from "../../types/masterProfile";
import {
  RESUME_TEMPLATE_STYLES,
  SKILL_CATEGORY_OPTIONS,
  type LLMProvidersStatusResponse,
  type ResumeTemplateStyle,
  type SkillCategoryKey,
  type TailoredContent,
  type TailoredResumeRead,
  type TailorLanguage,
  type TailorPromoteSkillRequest,
  type TailorTone,
} from "../../types/tailoredResume";
import { formatDateTimeBRT } from "../../utils/date";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface TailorContextPanelProps {
  jobs: JobPostingRead[];
  selectedJobId: string;
  selectedJob: JobPostingRead | null;
  linkedApplication?: ApplicationDetailRead | null;
  profiles: MasterProfileRead[];
  selectedProfileId: string;
  targetLanguage: TailorLanguage;
  tone: TailorTone;
  templateStyle: ResumeTemplateStyle;
  additionalInstructions: string;
  providersStatus: LLMProvidersStatusResponse | null;
  versions: TailoredResumeRead[];
  activeResume: TailoredResumeRead | null;
  draftContent: TailoredContent | null;
  isGenerating: boolean;
  isBusy?: boolean;
  onSelectJob: (jobId: string) => void;
  onClearLinkedApplication?: () => void;
  onSelectProfile: (profileId: string) => void;
  onChangeLanguage: (language: TailorLanguage) => void;
  onChangeTone: (tone: TailorTone) => void;
  onChangeTemplateStyle: (style: ResumeTemplateStyle) => void;
  onChangeInstructions: (instructions: string) => void;
  onSelectVersion: (resumeId: string) => void;
  onGenerate: () => void;
  onPromoteSkill: (payload: TailorPromoteSkillRequest) => Promise<void>;
}

const PROVIDER_LABELS: Record<string, string> = {
  gemini: "Gemini Free",
  groq: "Groq Free",
  ollama: "Ollama Local",
};

function inferDefaultCategory(skillName: string): SkillCategoryKey {
  const norm = skillName.trim().toLowerCase();
  if (/^(python|java|javascript|typescript|go|golang|c#|ruby|php|sql|r|scala|rust|kotlin)$/.test(norm)) {
    return "languages";
  }
  if (/^(react|next|angular|vue|fastapi|django|flask|spring|nestjs|pandas|pyspark|dbt)$/.test(norm)) {
    return "frameworks";
  }
  if (/^(postgres|postgresql|mysql|mongodb|redis|bigquery|snowflake|oracle|sql server|dynamodb)$/.test(norm)) {
    return "databases";
  }
  if (/^(docker|kubernetes|aws|gcp|azure|terraform|linux|ci\/cd|github actions)$/.test(norm)) {
    return "devops";
  }
  if (/^(inglês|english|espanhol|spanish|francês|alemão)$/.test(norm)) {
    return "languages_spoken";
  }
  if (/^(comunicação|liderança|mentoria|scrum|agile|gestão|negociação)$/.test(norm)) {
    return "soft_skills";
  }
  return "tools";
}

export function TailorContextPanel({
  jobs,
  selectedJobId,
  selectedJob,
  linkedApplication = null,
  profiles,
  selectedProfileId,
  targetLanguage,
  tone,
  templateStyle,
  additionalInstructions,
  providersStatus,
  versions,
  activeResume,
  draftContent,
  isGenerating,
  isBusy = false,
  onSelectJob,
  onClearLinkedApplication,
  onSelectProfile,
  onChangeLanguage,
  onChangeTone,
  onChangeTemplateStyle,
  onChangeInstructions,
  onSelectVersion,
  onGenerate,
  onPromoteSkill,
}: TailorContextPanelProps) {
  const [promotingSkill, setPromotingSkill] = useState<string | null>(null);
  const [promoteCategory, setPromoteCategory] = useState<SkillCategoryKey>("tools");
  const [confirmedRealExperience, setConfirmedRealExperience] = useState(false);
  const [syncToMasterProfile, setSyncToMasterProfile] = useState(true);
  const [isPromotingSkill, setIsPromotingSkill] = useState(false);
  const [promoteError, setPromoteError] = useState<string | null>(null);

  function closePromoteModal() {
    if (isPromotingSkill) {
      return;
    }
    setPromotingSkill(null);
    setConfirmedRealExperience(false);
    setSyncToMasterProfile(true);
    setPromoteError(null);
  }

  useEscapeKey(promotingSkill !== null && !isPromotingSkill, closePromoteModal);

  function openPromoteModal(skillName: string) {
    setPromotingSkill(skillName);
    setPromoteCategory(inferDefaultCategory(skillName));
    setConfirmedRealExperience(false);
    setSyncToMasterProfile(true);
    setPromoteError(null);
  }

  async function handleConfirmPromote(event: FormEvent) {
    event.preventDefault();
    if (!promotingSkill || !confirmedRealExperience || isPromotingSkill) {
      return;
    }
    setIsPromotingSkill(true);
    setPromoteError(null);
    try {
      await onPromoteSkill({
        skill: promotingSkill,
        category: promoteCategory,
        sync_to_master_profile: syncToMasterProfile,
        confirmed_real_experience: confirmedRealExperience,
      });
      setPromotingSkill(null);
      setConfirmedRealExperience(false);
      setSyncToMasterProfile(true);
    } catch (err: unknown) {
      setPromoteError(
        err instanceof Error
          ? err.message
          : "Não foi possível adicionar a competência ao currículo.",
      );
    } finally {
      setIsPromotingSkill(false);
    }
  }

  const matchedSkills =
    activeResume?.matched_skills_after ?? selectedJob?.ats_breakdown.matched_skills ?? [];
  const missingSkills =
    activeResume?.missing_skills_after ?? selectedJob?.ats_breakdown.missing_skills ?? [];
  const warnings = draftContent?.anti_hallucination_warnings ?? [];

  const scoreBefore = activeResume?.ats_score_before ?? selectedJob?.ats_score ?? null;
  const scoreAfter = activeResume?.ats_score_after ?? null;
  const scoreDelta =
    scoreBefore !== null && scoreAfter !== null ? scoreAfter - scoreBefore : null;

  const selectedStyleMeta =
    RESUME_TEMPLATE_STYLES.find((item) => item.value === templateStyle) ??
    RESUME_TEMPLATE_STYLES[0];

  return (
    <div className="space-y-4">
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-slate-900">Configuração da Adaptação</h2>
          {activeResume && (
            <span className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700">
              <Cpu className="h-3 w-3 text-slate-500" />
              <span>{activeResume.llm_provider_used}</span>
            </span>
          )}
        </div>

        <div className="space-y-3">
          {linkedApplication && !selectedJobId && (
            <div className="flex items-start justify-between gap-2 rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs text-indigo-950">
              <div>
                <p className="font-semibold">
                  Candidatura vinculada: {linkedApplication.company_name}
                </p>
                <p className="text-indigo-800">{linkedApplication.role_title}</p>
              </div>
              {onClearLinkedApplication && (
                <button
                  type="button"
                  onClick={onClearLinkedApplication}
                  className="shrink-0 rounded border border-indigo-300 bg-white px-2 py-0.5 text-[11px] font-medium text-indigo-800 hover:bg-indigo-100"
                >
                  Desvincular
                </button>
              )}
            </div>
          )}

          <div>
            <label
              htmlFor="studio-job-select"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Vaga alvo (Radar)
            </label>
            <select
              id="studio-job-select"
              value={selectedJobId}
              onChange={(event) => onSelectJob(event.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            >
              {linkedApplication && !selectedJobId && (
                <option value="">
                  Usando candidatura externa ({linkedApplication.company_name} —{" "}
                  {linkedApplication.role_title})
                </option>
              )}
              {jobs.length === 0 ? (
                <option value="">Nenhuma vaga cadastrada no Radar</option>
              ) : (
                jobs.map((job) => (
                  <option key={job.id} value={job.id}>
                    {job.company_name} — {job.title} ({job.ats_score}%)
                  </option>
                ))
              )}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-1">
              <label
                htmlFor="studio-profile-select"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Perfil Mestre
              </label>
              <select
                id="studio-profile-select"
                value={selectedProfileId}
                onChange={(event) => onSelectProfile(event.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              >
                {profiles.length === 0 ? (
                  <option value="">Sem perfil</option>
                ) : (
                  profiles.map((profile) => (
                    <option key={profile.id} value={profile.id}>
                      {profile.profile_name}
                    </option>
                  ))
                )}
              </select>
            </div>

            <div>
              <label
                htmlFor="studio-language-select"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Idioma de saída
              </label>
              <select
                id="studio-language-select"
                value={targetLanguage}
                onChange={(event) => onChangeLanguage(event.target.value as TailorLanguage)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              >
                <option value="pt-BR">Português (BR)</option>
                <option value="en">Inglês (Internacional)</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="studio-tone-select"
                className="mb-1 block text-xs font-medium text-slate-700"
              >
                Tom do texto
              </label>
              <select
                id="studio-tone-select"
                value={tone}
                onChange={(event) => onChangeTone(event.target.value as TailorTone)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              >
                <option value="objetivo">Objetivo</option>
                <option value="tecnico">Técnico</option>
                <option value="executivo">Executivo</option>
              </select>
            </div>
          </div>

          <div>
            <span className="mb-1 block text-xs font-medium text-slate-700">
              Estilo visual ATS-Clean
            </span>
            <div
              className="grid grid-cols-3 gap-1.5"
              role="group"
              aria-label="Estilo visual do currículo"
            >
              {RESUME_TEMPLATE_STYLES.map((styleOption) => {
                const isSelected = templateStyle === styleOption.value;
                return (
                  <button
                    key={styleOption.value}
                    type="button"
                    aria-pressed={isSelected}
                    onClick={() => onChangeTemplateStyle(styleOption.value)}
                    className={`rounded-lg border px-2 py-1.5 text-center text-[11px] font-medium transition ${
                      isSelected
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    {styleOption.label}
                  </button>
                );
              })}
            </div>
            <p className="mt-1 text-[11px] text-slate-500">{selectedStyleMeta.description}</p>
          </div>

          <div>
            <label
              htmlFor="studio-extra-instructions"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Instrução opcional (sem inventar fatos)
            </label>
            <input
              id="studio-extra-instructions"
              type="text"
              maxLength={400}
              value={additionalInstructions}
              onChange={(event) => onChangeInstructions(event.target.value)}
              placeholder="Ex.: Priorizar experiências com atendimento, análise de dados ou APIs."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <button
            type="button"
            disabled={
              isGenerating ||
              isBusy ||
              (!selectedJobId && !linkedApplication) ||
              profiles.length === 0
            }
            onClick={onGenerate}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Adaptando currículo com IA gratuita...</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                <span>Adaptar Currículo e Gerar PDF/DOCX</span>
              </>
            )}
          </button>
        </div>

        {providersStatus && (
          <div className="mt-3 border-t border-slate-100 pt-3">
            <p className="mb-1.5 text-[11px] font-medium text-slate-500">
              Motor de IA Gratuito{" "}
              {providersStatus.priority_mode === "performance"
                ? "(Prioridade por Desempenho)"
                : providersStatus.priority_mode === "provider_first"
                  ? "(Por Provedor)"
                  : providersStatus.priority_mode
                    ? "(Ordem Personalizada)"
                    : ""}
              :
            </p>
            <div className="flex flex-wrap gap-1.5">
              {providersStatus.providers.map((prov) => {
                const isReady =
                  prov.provider === "ollama" ? Boolean(prov.reachable) : prov.configured;
                return (
                  <span
                    key={prov.provider}
                    title={`Modelos: ${prov.model}`}
                    className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                      isReady
                        ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                        : "border-slate-200 bg-slate-50 text-slate-500"
                    }`}
                  >
                    <span
                      className={`h-1.5 w-1.5 rounded-full ${
                        isReady ? "bg-emerald-500" : "bg-slate-400"
                      }`}
                    />
                    <span>{PROVIDER_LABELS[prov.provider] ?? prov.provider}</span>
                  </span>
                );
              })}
            </div>
            {providersStatus.execution_queue && providersStatus.execution_queue.length > 0 && (
              <p
                className="mt-1.5 truncate font-mono text-[10px] text-slate-400"
                title={providersStatus.execution_queue.join(" -> ")}
              >
                Ordem: {providersStatus.execution_queue.slice(0, 4).join(" -> ")}
                {providersStatus.execution_queue.length > 4
                  ? ` (+${providersStatus.execution_queue.length - 4})`
                  : ""}
              </p>
            )}
          </div>
        )}
      </section>

      {versions.length > 0 && (
        <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="mb-2 flex items-center gap-1.5">
            <FileCheck2 className="h-4 w-4 text-slate-600" />
            <h3 className="text-xs font-semibold text-slate-900">
              Versões adaptadas desta vaga ({versions.length})
            </h3>
          </div>
          <select
            aria-label="Selecionar versão adaptada"
            value={activeResume?.id ?? ""}
            onChange={(event) => onSelectVersion(event.target.value)}
            className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs text-slate-800 focus:border-slate-500 focus:outline-none"
          >
            {versions.map((version, index) => (
              <option key={version.id} value={version.id}>
                v{versions.length - index} • {formatDateTimeBRT(version.created_at)} • ATS{" "}
                {version.ats_score_after}% ({version.llm_provider_used})
              </option>
            ))}
          </select>
        </section>
      )}

      {(selectedJob || activeResume) && (
        <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-xs font-semibold text-slate-900">Aderência ATS & Lacunas</h3>
              <p className="text-[11px] text-slate-500">
                {selectedJob
                  ? `${selectedJob.company_name} — ${selectedJob.title}`
                  : `${activeResume?.company_name ?? ""} — ${activeResume?.role_title ?? ""}`}
              </p>
            </div>

            {scoreBefore !== null && (
              <div className="flex items-center gap-2">
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-center">
                  <div className="text-[10px] uppercase text-slate-500">Original</div>
                  <div className="text-xs font-bold text-slate-700 tabular-nums">
                    {scoreBefore}%
                  </div>
                </div>
                {scoreAfter !== null && (
                  <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 text-center">
                    <div className="flex items-center justify-center gap-1 text-[10px] uppercase text-emerald-700">
                      <TrendingUp className="h-3 w-3" />
                      <span>Adaptado</span>
                    </div>
                    <div className="text-xs font-bold text-emerald-900 tabular-nums">
                      {scoreAfter}%
                      {scoreDelta !== null && scoreDelta !== 0 && (
                        <span className="ml-1 text-[10px] font-semibold">
                          ({scoreDelta > 0 ? `+${scoreDelta}` : scoreDelta} pts)
                        </span>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>

          <div>
            <p className="mb-1.5 flex items-center gap-1 text-xs font-semibold text-emerald-800">
              <CheckCircle2 className="h-3.5 w-3.5" />
              <span>Competências comprovadas encontradas ({matchedSkills.length})</span>
            </p>
            {matchedSkills.length > 0 ? (
              <div className="flex flex-wrap gap-1.5">
                {matchedSkills.map((skill) => (
                  <span
                    key={skill}
                    className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                  >
                    {skill}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-xs text-slate-500">Nenhuma correspondência direta mapeada.</p>
            )}
          </div>

          <div>
            <p className="mb-1.5 flex items-center gap-1 text-xs font-semibold text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5" />
              <span>Lacunas reais não incluídas ({missingSkills.length})</span>
            </p>
            {missingSkills.length > 0 ? (
              <div className="space-y-2">
                <div className="flex flex-wrap gap-1.5">
                  {missingSkills.map((skill) => (
                    <div
                      key={skill}
                      className="inline-flex items-center gap-1.5 rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-950"
                    >
                      <span>{skill}</span>
                      {activeResume && (
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => openPromoteModal(skill)}
                          className="inline-flex items-center gap-0.5 rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold text-amber-900 ring-1 ring-amber-300 transition hover:bg-amber-100 disabled:opacity-50"
                        >
                          <Plus className="h-2.5 w-2.5" />
                          <span>Eu domino</span>
                        </button>
                      )}
                    </div>
                  ))}
                </div>
                <p className="rounded-lg border border-amber-200/70 bg-amber-50/70 px-2.5 py-1.5 text-[11px] text-amber-900">
                  {activeResume
                    ? "Regra Anti-Alucinação: lacunas reais só entram no currículo após você confirmar experiência real em \"Eu domino\"."
                    : "Regra Anti-Alucinação: lacunas reais do Perfil Mestre não são adicionadas automaticamente ao currículo."}
                </p>
              </div>
            ) : (
              <p className="text-xs text-emerald-700">
                Seu Perfil Mestre cobre os principais termos identificados na vaga.
              </p>
            )}
          </div>

          {warnings.length > 0 && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                <ShieldAlert className="h-3.5 w-3.5 text-amber-600" />
                <span>Guardião Anti-Alucinação ({warnings.length} filtro(s) aplicado(s))</span>
              </p>
              <ul className="list-disc space-y-1 pl-4 text-[11px] text-slate-600">
                {warnings.map((warning, idx) => (
                  <li key={idx}>{warning}</li>
                ))}
              </ul>
            </div>
          )}

          {selectedJob && (
            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <span className="flex items-center gap-1 text-xs font-semibold text-slate-800">
                  <ShieldCheck className="h-3.5 w-3.5 text-slate-600" />
                  <span>Requisitos e Descrição da Vaga</span>
                </span>
              </div>
              <div className="max-h-60 overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed whitespace-pre-line text-slate-700">
                {selectedJob.description_raw}
              </div>
            </div>
          )}
        </section>
      )}

      {promotingSkill && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="promote-skill-modal-title"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <h3 id="promote-skill-modal-title" className="text-sm font-semibold text-slate-900">
                Confirmar competência real: {promotingSkill}
              </h3>
              <button
                type="button"
                aria-label="Fechar confirmação"
                onClick={closePromoteModal}
                disabled={isPromotingSkill}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleConfirmPromote} className="space-y-4 p-5">
              {promoteError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
                >
                  {promoteError}
                </div>
              )}

              <div className="rounded-lg border border-amber-200 bg-amber-50/70 px-3 py-2.5 text-xs text-amber-950">
                Para manter a integridade do currículo e evitar reprovações em entrevistas, confirme
                apenas competências que você realmente domina.
              </div>

              <div>
                <label
                  htmlFor="promote-skill-category"
                  className="mb-1 block text-xs font-medium text-slate-700"
                >
                  Categoria de competências no currículo
                </label>
                <select
                  id="promote-skill-category"
                  value={promoteCategory}
                  onChange={(event) => setPromoteCategory(event.target.value as SkillCategoryKey)}
                  disabled={isPromotingSkill}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                >
                  {SKILL_CATEGORY_OPTIONS.map((opt) => (
                    <option key={opt.key} value={opt.key}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>

              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-800">
                <input
                  type="checkbox"
                  checked={confirmedRealExperience}
                  onChange={(event) => setConfirmedRealExperience(event.target.checked)}
                  disabled={isPromotingSkill}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"
                />
                <span className="font-medium">
                  Confirmo que possuo experiência real com esta competência *
                </span>
              </label>

              <label className="flex cursor-pointer items-start gap-2.5 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={syncToMasterProfile}
                  onChange={(event) => setSyncToMasterProfile(event.target.checked)}
                  disabled={isPromotingSkill}
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"
                />
                <span>Salvar também no meu perfil (para futuras vagas)</span>
              </label>

              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={closePromoteModal}
                  disabled={isPromotingSkill}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={!confirmedRealExperience || isPromotingSkill}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {isPromotingSkill ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Adicionando...</span>
                    </>
                  ) : (
                    <>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Confirmar e incluir</span>
                    </>
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
