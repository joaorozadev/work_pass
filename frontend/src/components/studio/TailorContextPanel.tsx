import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  FileCheck2,
  Loader2,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import type { ApplicationDetailRead } from "../../types/application";
import type { JobPostingRead } from "../../types/jobPosting";
import type { MasterProfileRead } from "../../types/masterProfile";
import type {
  LLMProvidersStatusResponse,
  TailoredContent,
  TailoredResumeRead,
  TailorLanguage,
  TailorTone,
} from "../../types/tailoredResume";
import { formatDateTimeBRT } from "../../utils/date";

interface TailorContextPanelProps {
  jobs: JobPostingRead[];
  selectedJobId: string;
  selectedJob: JobPostingRead | null;
  linkedApplication?: ApplicationDetailRead | null;
  profiles: MasterProfileRead[];
  selectedProfileId: string;
  targetLanguage: TailorLanguage;
  tone: TailorTone;
  additionalInstructions: string;
  providersStatus: LLMProvidersStatusResponse | null;
  versions: TailoredResumeRead[];
  activeResume: TailoredResumeRead | null;
  draftContent: TailoredContent | null;
  isGenerating: boolean;
  onSelectJob: (jobId: string) => void;
  onClearLinkedApplication?: () => void;
  onSelectProfile: (profileId: string) => void;
  onChangeLanguage: (language: TailorLanguage) => void;
  onChangeTone: (tone: TailorTone) => void;
  onChangeInstructions: (instructions: string) => void;
  onSelectVersion: (resumeId: string) => void;
  onGenerate: () => void;
}

const PROVIDER_LABELS: Record<string, string> = {
  gemini: "Gemini Free",
  groq: "Groq Free",
  ollama: "Ollama Local",
};

export function TailorContextPanel({
  jobs,
  selectedJobId,
  selectedJob,
  linkedApplication = null,
  profiles,
  selectedProfileId,
  targetLanguage,
  tone,
  additionalInstructions,
  providersStatus,
  versions,
  activeResume,
  draftContent,
  isGenerating,
  onSelectJob,
  onClearLinkedApplication,
  onSelectProfile,
  onChangeLanguage,
  onChangeTone,
  onChangeInstructions,
  onSelectVersion,
  onGenerate,
}: TailorContextPanelProps) {
  const matchedSkills =
    activeResume?.matched_skills_after ?? selectedJob?.ats_breakdown.matched_skills ?? [];
  const missingSkills =
    activeResume?.missing_skills_after ?? selectedJob?.ats_breakdown.missing_skills ?? [];
  const warnings = draftContent?.anti_hallucination_warnings ?? [];

  const scoreBefore = activeResume?.ats_score_before ?? selectedJob?.ats_score ?? null;
  const scoreAfter = activeResume?.ats_score_after ?? null;
  const scoreDelta =
    scoreBefore !== null && scoreAfter !== null ? scoreAfter - scoreBefore : null;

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
                  Candidatura do Kanban: {linkedApplication.company_name}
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
                Trilha Perfil Mestre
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
                <option value="en">Inglês (ATS EUA)</option>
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
              placeholder="Ex.: Priorizar entregas com FastAPI, ETL e otimização de consultas SQL."
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <button
            type="button"
            disabled={isGenerating || (!selectedJobId && !linkedApplication) || profiles.length === 0}
            onClick={onGenerate}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Adaptando currículo no roteador gratuito...</span>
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
              Cadeia LLM Custo Zero:
            </p>
            <div className="flex flex-wrap gap-1.5">
              {providersStatus.providers.map((prov) => {
                const isReady =
                  prov.provider === "ollama" ? Boolean(prov.reachable) : prov.configured;
                return (
                  <span
                    key={prov.provider}
                    title={`Modelo: ${prov.model}`}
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

      {selectedJob && (
        <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h3 className="text-xs font-semibold text-slate-900">Aderência ATS & Lacunas</h3>
              <p className="text-[11px] text-slate-500">
                {selectedJob.company_name} — {selectedJob.title}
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
              <span>Skills comprovadas encontradas ({matchedSkills.length})</span>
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
                    <span
                      key={skill}
                      className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-900"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
                <p className="rounded-lg border border-amber-200/70 bg-amber-50/70 px-2.5 py-1.5 text-[11px] text-amber-900">
                  Regra Anti-Alucinação: lacunas reais do Perfil Mestre não são adicionadas
                  automaticamente ao currículo.
                </p>
              </div>
            ) : (
              <p className="text-xs text-emerald-700">
                Seu Perfil Mestre cobre todos os termos técnicos identificados na vaga.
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
        </section>
      )}
    </div>
  );
}
