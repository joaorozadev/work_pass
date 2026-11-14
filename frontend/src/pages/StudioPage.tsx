import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Download,
  Eye,
  FileText,
  Loader2,
  MessageSquare,
  Save,
  Sparkles,
} from "lucide-react";
import { MessagesTabPanel } from "../components/studio/MessagesTabPanel";
import { ResumeAtsPreview } from "../components/studio/ResumeAtsPreview";
import { TailorContextPanel } from "../components/studio/TailorContextPanel";
import { TailoredResumeEditor } from "../components/studio/TailoredResumeEditor";
import { getApplicationDetail } from "../services/applications";
import { getJobDetail, listJobs } from "../services/jobs";
import { listMasterProfiles } from "../services/masterProfiles";
import {
  generateTailoredResume,
  getLlmProvidersStatus,
  getTailoredDownloadUrl,
  listTailoredResumes,
  updateTailoredResume,
} from "../services/tailor";
import type { ApplicationDetailRead } from "../types/application";
import type { JobPostingRead } from "../types/jobPosting";
import type { MasterProfileRead } from "../types/masterProfile";
import type {
  LLMProvidersStatusResponse,
  TailoredContent,
  TailoredResumeRead,
  TailorLanguage,
  TailorTone,
} from "../types/tailoredResume";

type StudioTab = "editor" | "preview" | "messages";

interface StudioPageProps {
  initialJobId?: string | null;
  initialApplicationId?: string | null;
}

export function StudioPage({
  initialJobId = null,
  initialApplicationId = null,
}: StudioPageProps) {
  const [jobs, setJobs] = useState<JobPostingRead[]>([]);
  const [profiles, setProfiles] = useState<MasterProfileRead[]>([]);
  const [selectedJobId, setSelectedJobId] = useState<string>("");
  const [linkedApplication, setLinkedApplication] = useState<ApplicationDetailRead | null>(null);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");
  const [targetLanguage, setTargetLanguage] = useState<TailorLanguage>("pt-BR");
  const [tone, setTone] = useState<TailorTone>("objetivo");
  const [additionalInstructions, setAdditionalInstructions] = useState("");
  const [providersStatus, setProvidersStatus] =
    useState<LLMProvidersStatusResponse | null>(null);

  const [versions, setVersions] = useState<TailoredResumeRead[]>([]);
  const [activeResume, setActiveResume] = useState<TailoredResumeRead | null>(null);
  const [draftContent, setDraftContent] = useState<TailoredContent | null>(null);
  const [draftPitch, setDraftPitch] = useState("");
  const [draftWhyCompany, setDraftWhyCompany] = useState("");
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);

  const [activeTab, setActiveTab] = useState<StudioTab>("editor");
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "success" | "error";
    text: string;
  } | null>(null);

  const hydrateDraftFromResume = useCallback((resume: TailoredResumeRead | null) => {
    setActiveResume(resume);
    setDraftContent(resume ? resume.tailored_content : null);
    setDraftPitch(resume?.recruiter_pitch ?? "");
    setDraftWhyCompany(resume?.why_company_answer ?? "");
    setHasUnsavedChanges(false);
  }, []);

  useEffect(() => {
    let active = true;
    setIsInitialLoading(true);
    Promise.all([
      listMasterProfiles(),
      listJobs({ limit: 100, include_hidden: false }),
      getLlmProvidersStatus(),
      listTailoredResumes({ limit: 20 }),
      !initialJobId && initialApplicationId
        ? getApplicationDetail(initialApplicationId).catch(() => null)
        : Promise.resolve(null),
    ])
      .then(async ([loadedProfiles, jobListResponse, statusData, existingResumes, appDetail]) => {
        if (!active) {
          return;
        }
        const targetInitialJobId = initialJobId ?? appDetail?.job_posting_id ?? null;
        let loadedJobs = jobListResponse.items;
        if (targetInitialJobId && !loadedJobs.some((item) => item.id === targetInitialJobId)) {
          try {
            const targetJob = await getJobDetail(targetInitialJobId);
            loadedJobs = [targetJob, ...loadedJobs];
          } catch {
            // Mantem listagem disponivel caso a vaga especifica tenha sido removida
          }
        }

        if (!active) {
          return;
        }
        setProfiles(loadedProfiles);
        setJobs(loadedJobs);
        setProvidersStatus(statusData);

        const defaultProfile =
          loadedProfiles.find((p) => p.is_default) ?? loadedProfiles[0] ?? null;
        if (defaultProfile) {
          setSelectedProfileId(defaultProfile.id);
        }

        if (appDetail && !targetInitialJobId) {
          setLinkedApplication(appDetail);
          setSelectedJobId("");
          const appVersions = await listTailoredResumes({
            application_id: appDetail.id,
            limit: 20,
          }).catch(() => []);
          if (!active) {
            return;
          }
          setVersions(appVersions);
          hydrateDraftFromResume(appVersions[0] ?? null);
          return;
        }

        setLinkedApplication(null);
        const resolvedJobId =
          targetInitialJobId ??
          existingResumes.find((r) => r.job_posting_id)?.job_posting_id ??
          loadedJobs[0]?.id ??
          "";
        setSelectedJobId(resolvedJobId);

        if (resolvedJobId) {
          const matchingVersions = existingResumes.filter(
            (r) => r.job_posting_id === resolvedJobId,
          );
          setVersions(matchingVersions);
          hydrateDraftFromResume(matchingVersions[0] ?? null);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setFeedback({
            kind: "error",
            text:
              err instanceof Error
                ? err.message
                : "Falha ao carregar dados do Estúdio de Currículo.",
          });
        }
      })
      .finally(() => {
        if (active) {
          setIsInitialLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [initialJobId, initialApplicationId, hydrateDraftFromResume]);

  const selectedJob = useMemo(
    () => jobs.find((item) => item.id === selectedJobId) ?? null,
    [jobs, selectedJobId],
  );

  async function handleSelectJob(nextJobId: string) {
    setLinkedApplication(null);
    setSelectedJobId(nextJobId);
    setFeedback(null);
    if (!nextJobId) {
      setVersions([]);
      hydrateDraftFromResume(null);
      return;
    }

    try {
      const jobVersions = await listTailoredResumes({ job_posting_id: nextJobId, limit: 20 });
      setVersions(jobVersions);
      hydrateDraftFromResume(jobVersions[0] ?? null);
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao carregar versões da vaga.",
      });
    }
  }

  function handleSelectVersion(resumeId: string) {
    const found = versions.find((v) => v.id === resumeId) ?? null;
    hydrateDraftFromResume(found);
    setFeedback(null);
  }

  async function handleGenerate() {
    if (!selectedJobId && !linkedApplication) {
      return;
    }
    setIsGenerating(true);
    setFeedback(null);
    try {
      const created = await generateTailoredResume({
        job_posting_id: selectedJobId || null,
        application_id: !selectedJobId && linkedApplication ? linkedApplication.id : null,
        master_profile_id: selectedProfileId || null,
        target_language: targetLanguage,
        tone,
        additional_instructions: additionalInstructions.trim() || null,
      });
      setVersions((prev) => [created, ...prev]);
      hydrateDraftFromResume(created);
      setActiveTab("editor");
      setFeedback({
        kind: "success",
        text: `Currículo adaptado via ${created.llm_provider_used}. Score ATS: ${created.ats_score_before}% → ${created.ats_score_after}%.`,
      });
      getLlmProvidersStatus()
        .then(setProvidersStatus)
        .catch(() => undefined);
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Não foi possível adaptar o currículo com os provedores disponíveis.",
      });
      getLlmProvidersStatus()
        .then(setProvidersStatus)
        .catch(() => undefined);
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSaveChanges() {
    if (!activeResume || !draftContent) {
      return;
    }
    setIsSaving(true);
    setFeedback(null);
    try {
      const updated = await updateTailoredResume(activeResume.id, {
        tailored_content: draftContent,
        recruiter_pitch: draftPitch.trim() || null,
        why_company_answer: draftWhyCompany.trim() || null,
        regenerate_files: true,
      });
      setVersions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      hydrateDraftFromResume(updated);
      setFeedback({
        kind: "success",
        text: `Edições salvas! Score ATS atualizado para ${updated.ats_score_after}% e arquivos PDF/DOCX regenerados.`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar alterações do currículo.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  if (isInitialLoading) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-slate-500" />
        <span>Carregando Estúdio de Adaptação...</span>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {feedback && (
        <div
          className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs ${
            feedback.kind === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          {feedback.kind === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-5">
          <TailorContextPanel
            jobs={jobs}
            selectedJobId={selectedJobId}
            selectedJob={selectedJob}
            linkedApplication={linkedApplication}
            profiles={profiles}
            selectedProfileId={selectedProfileId}
            targetLanguage={targetLanguage}
            tone={tone}
            additionalInstructions={additionalInstructions}
            providersStatus={providersStatus}
            versions={versions}
            activeResume={activeResume}
            draftContent={draftContent}
            isGenerating={isGenerating}
            onSelectJob={handleSelectJob}
            onClearLinkedApplication={() => {
              setLinkedApplication(null);
              if (jobs[0]?.id) {
                void handleSelectJob(jobs[0].id);
              }
            }}
            onSelectProfile={setSelectedProfileId}
            onChangeLanguage={setTargetLanguage}
            onChangeTone={setTone}
            onChangeInstructions={setAdditionalInstructions}
            onSelectVersion={handleSelectVersion}
            onGenerate={handleGenerate}
          />
        </div>

        <div className="lg:col-span-7">
          <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-4 py-3">
              <div className="flex flex-wrap items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setActiveTab("editor")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    activeTab === "editor"
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <FileText className="h-3.5 w-3.5" />
                  <span>Editor Interativo</span>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("preview")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    activeTab === "preview"
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Eye className="h-3.5 w-3.5" />
                  <span>Prévia ATS-Clean</span>
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("messages")}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    activeTab === "messages"
                      ? "bg-slate-900 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <MessageSquare className="h-3.5 w-3.5" />
                  <span>Mensagens Prontas</span>
                </button>
              </div>

              {activeResume && (
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={isSaving}
                    onClick={handleSaveChanges}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      hasUnsavedChanges
                        ? "bg-amber-600 text-white hover:bg-amber-500"
                        : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                    } disabled:opacity-50`}
                  >
                    {isSaving ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <Save className="h-3.5 w-3.5" />
                    )}
                    <span>{hasUnsavedChanges ? "Salvar Alterações" : "Recalcular ATS"}</span>
                  </button>

                  <a
                    href={getTailoredDownloadUrl(activeResume.id, "pdf")}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>PDF</span>
                  </a>

                  <a
                    href={getTailoredDownloadUrl(activeResume.id, "docx")}
                    target="_blank"
                    rel="noreferrer noopener"
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>DOCX</span>
                  </a>
                </div>
              )}
            </div>

            <div className="p-5">
              {!activeResume || !draftContent ? (
                <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-16 text-center">
                  <Sparkles className="mx-auto h-8 w-8 text-slate-400" />
                  <h3 className="mt-3 text-sm font-semibold text-slate-900">
                    Nenhuma adaptação gerada para esta vaga ainda
                  </h3>
                  <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-slate-600">
                    Escolha a vaga alvo e sua trilha no painel à esquerda e clique em
                    &quot;Adaptar Currículo e Gerar PDF/DOCX&quot;. A IA gratuita reordenará
                    apenas fatos reais do seu Perfil Mestre sem inventar experiências.
                  </p>
                </div>
              ) : activeTab === "editor" ? (
                <TailoredResumeEditor
                  content={draftContent}
                  onChange={(next) => {
                    setDraftContent(next);
                    setHasUnsavedChanges(true);
                  }}
                />
              ) : activeTab === "preview" ? (
                <ResumeAtsPreview htmlPreview={activeResume.html_preview} />
              ) : (
                <MessagesTabPanel
                  recruiterPitch={draftPitch}
                  whyCompanyAnswer={draftWhyCompany}
                  onChangeRecruiterPitch={(value) => {
                    setDraftPitch(value);
                    setHasUnsavedChanges(true);
                  }}
                  onChangeWhyCompanyAnswer={(value) => {
                    setDraftWhyCompany(value);
                    setHasUnsavedChanges(true);
                  }}
                />
              )}
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
