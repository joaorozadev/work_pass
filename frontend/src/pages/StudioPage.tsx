import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Columns2,
  Download,
  Eye,
  FileText,
  LayoutTemplate,
  Loader2,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  RotateCcw,
  Save,
  Sparkles,
  X,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { AtsDiagnosticsCard } from "../components/studio/AtsDiagnosticsCard";
import { MessagesTabPanel } from "../components/studio/MessagesTabPanel";
import { ResumeAtsPreview } from "../components/studio/ResumeAtsPreview";
import { TailorContextPanel } from "../components/studio/TailorContextPanel";
import { TailoredResumeEditor } from "../components/studio/TailoredResumeEditor";
import { isAbortError } from "../services/api";
import { getApplicationDetail } from "../services/applications";
import { getJobDetail, listJobs } from "../services/jobs";
import { listMasterProfiles } from "../services/masterProfiles";
import {
  generateTailoredResume,
  getLlmProvidersStatus,
  getTailoredDownloadUrl,
  listTailoredResumes,
  optimizeTailoredResumeAts,
  promoteSkillToTailoredResume,
  restoreAiVersion,
  updateTailoredResume,
} from "../services/tailor";
import type { ApplicationDetailRead } from "../types/application";
import type { JobPostingRead } from "../types/jobPosting";
import type { MasterProfileRead } from "../types/masterProfile";
import {
  RESUME_TEMPLATE_STYLES,
  type LLMProvidersStatusResponse,
  type ResumeTemplateStyle,
  type TailoredContent,
  type TailoredResumeRead,
  type TailorLanguage,
  type TailorPromoteSkillRequest,
  type TailorTone,
} from "../types/tailoredResume";
import { useEscapeKey } from "../utils/useEscapeKey";

type StudioTab = "editor" | "preview" | "side-by-side" | "messages";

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
  const [templateStyle, setTemplateStyle] = useState<ResumeTemplateStyle>("classic");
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
  const [isContextCollapsed, setIsContextCollapsed] = useState(false);
  const [isInitialLoading, setIsInitialLoading] = useState(true);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [isRestoring, setIsRestoring] = useState(false);
  const [isRestoreConfirmOpen, setIsRestoreConfirmOpen] = useState(false);
  const [downloadNonce, setDownloadNonce] = useState(0);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const mountedRef = useRef(true);
  const selectJobAbortRef = useRef<AbortController | null>(null);
  const selectJobSeqRef = useRef(0);

  const isBusy = isGenerating || isSaving || isOptimizing || isRestoring;

  const hydrateDraftFromResume = useCallback((resume: TailoredResumeRead | null) => {
    setActiveResume(resume);
    setDraftContent(resume ? resume.tailored_content : null);
    setDraftPitch(resume?.recruiter_pitch ?? "");
    setDraftWhyCompany(resume?.why_company_answer ?? "");
    if (resume?.tailored_content.template_style) {
      setTemplateStyle(resume.tailored_content.template_style);
    }
    setHasUnsavedChanges(false);
  }, []);

  useEscapeKey(isRestoreConfirmOpen && !isRestoring, () => setIsRestoreConfirmOpen(false));

  const refreshProvidersStatus = useCallback(() => {
    getLlmProvidersStatus()
      .then((status) => {
        if (mountedRef.current) {
          setProvidersStatus(status);
        }
      })
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    mountedRef.current = true;
    const controller = new AbortController();
    setIsInitialLoading(true);
    Promise.all([
      listMasterProfiles(controller.signal),
      listJobs({ limit: 100, include_hidden: false }, controller.signal),
      getLlmProvidersStatus(controller.signal),
      listTailoredResumes({ limit: 20 }, controller.signal),
      !initialJobId && initialApplicationId
        ? getApplicationDetail(initialApplicationId, controller.signal).catch(() => null)
        : Promise.resolve(null),
    ])
      .then(async ([loadedProfiles, jobListResponse, statusData, existingResumes, appDetail]) => {
        if (!mountedRef.current || controller.signal.aborted) {
          return;
        }
        const targetInitialJobId = initialJobId ?? appDetail?.job_posting_id ?? null;
        let loadedJobs = jobListResponse.items;
        if (targetInitialJobId && !loadedJobs.some((item) => item.id === targetInitialJobId)) {
          try {
            const targetJob = await getJobDetail(targetInitialJobId, null, controller.signal);
            loadedJobs = [targetJob, ...loadedJobs];
          } catch {
            // Mantem listagem disponivel caso a vaga especifica tenha sido removida
          }
        }

        if (!mountedRef.current || controller.signal.aborted) {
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
          const appVersions = await listTailoredResumes(
            {
              application_id: appDetail.id,
              limit: 20,
            },
            controller.signal,
          ).catch(() => []);
          if (!mountedRef.current || controller.signal.aborted) {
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
        if (mountedRef.current && !isAbortError(err)) {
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
        if (mountedRef.current && !controller.signal.aborted) {
          setIsInitialLoading(false);
        }
      });

    return () => {
      mountedRef.current = false;
      controller.abort();
      selectJobAbortRef.current?.abort();
    };
  }, [initialJobId, initialApplicationId, hydrateDraftFromResume]);

  const selectedJob = useMemo(
    () => jobs.find((item) => item.id === selectedJobId) ?? null,
    [jobs, selectedJobId],
  );

  const activeMasterProfile = useMemo(
    () =>
      profiles.find(
        (profile) => profile.id === (activeResume?.master_profile_id ?? selectedProfileId),
      ) ?? null,
    [profiles, activeResume?.master_profile_id, selectedProfileId],
  );

  async function handleSelectJob(nextJobId: string) {
    selectJobAbortRef.current?.abort();
    const requestSeq = ++selectJobSeqRef.current;

    setLinkedApplication(null);
    setSelectedJobId(nextJobId);
    setFeedback(null);
    if (!nextJobId) {
      setVersions([]);
      hydrateDraftFromResume(null);
      return;
    }

    const controller = new AbortController();
    selectJobAbortRef.current = controller;
    try {
      const jobVersions = await listTailoredResumes(
        { job_posting_id: nextJobId, limit: 20 },
        controller.signal,
      );
      if (!mountedRef.current || requestSeq !== selectJobSeqRef.current) {
        return;
      }
      setVersions(jobVersions);
      hydrateDraftFromResume(jobVersions[0] ?? null);
    } catch (err: unknown) {
      if (isAbortError(err) || !mountedRef.current || requestSeq !== selectJobSeqRef.current) {
        return;
      }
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

  function handleTemplateStyleChange(nextStyle: ResumeTemplateStyle) {
    setTemplateStyle(nextStyle);
    if (draftContent && draftContent.template_style !== nextStyle) {
      setDraftContent({ ...draftContent, template_style: nextStyle });
      setHasUnsavedChanges(true);
    }
  }

  function handleDraftContentChange(nextContent: TailoredContent) {
    setDraftContent(nextContent);
    setHasUnsavedChanges(true);
  }

  async function persistCurrentDraft(regenerateFiles: boolean): Promise<TailoredResumeRead> {
    if (!activeResume || !draftContent) {
      throw new Error("Nenhum currículo selecionado para salvar.");
    }
    if (
      !draftContent.full_name.trim() ||
      !draftContent.email.trim() ||
      !draftContent.phone.trim() ||
      !draftContent.location.trim()
    ) {
      throw new Error(
        "Preencha nome completo, e-mail, telefone e localização na seção de Cabeçalho e Contato antes de salvar.",
      );
    }
    const normalizedContent: TailoredContent = {
      ...draftContent,
      target_language:
        draftContent.target_language ??
        activeResume.tailored_content.target_language ??
        targetLanguage,
      template_style:
        draftContent.template_style ??
        activeResume.tailored_content.template_style ??
        templateStyle,
    };
    const updated = await updateTailoredResume(activeResume.id, {
      tailored_content: normalizedContent,
      recruiter_pitch: draftPitch.trim() || null,
      why_company_answer: draftWhyCompany.trim() || null,
      regenerate_files: regenerateFiles,
    });
    if (mountedRef.current) {
      setVersions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      hydrateDraftFromResume(updated);
      if (regenerateFiles) {
        setDownloadNonce((prev) => prev + 1);
      }
    }
    return updated;
  }

  async function handleGenerate() {
    if ((!selectedJobId && !linkedApplication) || isBusy) {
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
        template_style: templateStyle,
        additional_instructions: additionalInstructions.trim() || null,
      });
      if (!mountedRef.current) {
        return;
      }
      setVersions((prev) => [created, ...prev]);
      hydrateDraftFromResume(created);
      setDownloadNonce((prev) => prev + 1);
      if (activeTab === "messages") {
        setActiveTab("editor");
      }
      setFeedback({
        kind: "success",
        text: `Currículo adaptado via ${created.llm_provider_used}. Score ATS: ${created.ats_score_before}% → ${created.ats_score_after}%.`,
      });
      refreshProvidersStatus();
    } catch (err: unknown) {
      if (mountedRef.current) {
        setFeedback({
          kind: "error",
          text:
            err instanceof Error
              ? err.message
              : "Não foi possível adaptar o currículo com os provedores disponíveis.",
        });
        refreshProvidersStatus();
      }
    } finally {
      if (mountedRef.current) {
        setIsGenerating(false);
      }
    }
  }

  async function handleSaveChanges() {
    if (!activeResume || !draftContent || isBusy) {
      return;
    }
    setIsSaving(true);
    setFeedback(null);
    try {
      const updated = await persistCurrentDraft(true);
      if (!mountedRef.current) {
        return;
      }
      setFeedback({
        kind: "success",
        text: `Edições salvas! Score ATS atualizado para ${updated.ats_score_after}% e arquivos PDF/DOCX regenerados.`,
      });
    } catch (err: unknown) {
      if (mountedRef.current) {
        setFeedback({
          kind: "error",
          text: err instanceof Error ? err.message : "Erro ao salvar alterações do currículo.",
        });
      }
    } finally {
      if (mountedRef.current) {
        setIsSaving(false);
      }
    }
  }

  async function handleOptimizeAts(focusInstructions: string | null) {
    if (!activeResume || isBusy) {
      return;
    }
    const previousScore = activeResume.ats_score_after;
    setIsOptimizing(true);
    setFeedback(null);
    try {
      if (hasUnsavedChanges) {
        await persistCurrentDraft(false);
      }
      const updated = await optimizeTailoredResumeAts(activeResume.id, {
        focus_instructions: focusInstructions,
        preserve_manual_edits: true,
      });
      if (!mountedRef.current) {
        return;
      }
      setVersions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
      hydrateDraftFromResume(updated);
      setDownloadNonce((prev) => prev + 1);
      const delta = updated.ats_score_after - previousScore;
      setFeedback({
        kind: "success",
        text:
          delta > 0
            ? `Otimização ATS concluída via ${updated.llm_provider_used}! Score ATS subiu de ${previousScore}% para ${updated.ats_score_after}% (+${delta} pts).`
            : `Otimização ATS concluída via ${updated.llm_provider_used} mantendo 100% de fidelidade ao Perfil Mestre (${updated.ats_score_after}%).`,
      });
      refreshProvidersStatus();
    } catch (err: unknown) {
      if (mountedRef.current) {
        setFeedback({
          kind: "error",
          text:
            err instanceof Error
              ? err.message
              : "Não foi possível executar a otimização ATS neste momento.",
        });
        refreshProvidersStatus();
      }
    } finally {
      if (mountedRef.current) {
        setIsOptimizing(false);
      }
    }
  }

  async function handlePromoteSkill(payload: TailorPromoteSkillRequest) {
    if (!activeResume) {
      throw new Error("Selecione ou gere uma versão adaptada antes de incluir competências.");
    }
    setFeedback(null);
    if (hasUnsavedChanges) {
      await persistCurrentDraft(false);
    }
    const updated = await promoteSkillToTailoredResume(activeResume.id, payload);
    if (!mountedRef.current) {
      return;
    }
    setVersions((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    hydrateDraftFromResume(updated);
    setDownloadNonce((prev) => prev + 1);
    if (payload.sync_to_master_profile) {
      listMasterProfiles()
        .then((reloadedProfiles) => {
          if (mountedRef.current) {
            setProfiles(reloadedProfiles);
          }
        })
        .catch(() => undefined);
    }
    setFeedback({
      kind: "success",
      text: `Competência "${payload.skill}" incluída com confirmação real${
        payload.sync_to_master_profile ? " e salva no Perfil Mestre" : ""
      }! Score ATS atualizado para ${updated.ats_score_after}%.`,
    });
  }

  async function handleConfirmRestoreAiVersion() {
    if (!activeResume || !activeResume.can_restore_ai_version || isRestoring) {
      return;
    }
    setIsRestoring(true);
    setFeedback(null);
    try {
      const restored = await restoreAiVersion(activeResume.id);
      if (!mountedRef.current) {
        return;
      }
      setVersions((prev) => prev.map((item) => (item.id === restored.id ? restored : item)));
      hydrateDraftFromResume(restored);
      setDownloadNonce((prev) => prev + 1);
      setIsRestoreConfirmOpen(false);
      setFeedback({
        kind: "success",
        text: `Versão original gerada pela IA restaurada! Score ATS: ${restored.ats_score_after}%.`,
      });
    } catch (err: unknown) {
      if (mountedRef.current) {
        setIsRestoreConfirmOpen(false);
        setFeedback({
          kind: "error",
          text:
            err instanceof Error
              ? err.message
              : "Não foi possível restaurar a versão original da IA.",
        });
      }
    } finally {
      if (mountedRef.current) {
        setIsRestoring(false);
      }
    }
  }

  if (isInitialLoading) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-slate-500" />
        <span>Carregando Estúdio de Currículo...</span>
      </div>
    );
  }

  const currentDraftStyle = draftContent?.template_style ?? templateStyle;
  const savedStyle = activeResume?.tailored_content.template_style ?? "classic";

  return (
    <div className="space-y-4">
      <FeedbackBanner feedback={feedback} />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {!isContextCollapsed && (
          <div className="lg:col-span-4">
            <TailorContextPanel
              jobs={jobs}
              selectedJobId={selectedJobId}
              selectedJob={selectedJob}
              linkedApplication={linkedApplication}
              profiles={profiles}
              selectedProfileId={selectedProfileId}
              targetLanguage={targetLanguage}
              tone={tone}
              templateStyle={templateStyle}
              additionalInstructions={additionalInstructions}
              providersStatus={providersStatus}
              versions={versions}
              activeResume={activeResume}
              draftContent={draftContent}
              isGenerating={isGenerating}
              isBusy={isBusy}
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
              onChangeTemplateStyle={handleTemplateStyleChange}
              onChangeInstructions={setAdditionalInstructions}
              onSelectVersion={handleSelectVersion}
              onGenerate={handleGenerate}
              onPromoteSkill={handlePromoteSkill}
            />
          </div>
        )}

        <div className={isContextCollapsed ? "space-y-4 lg:col-span-12" : "space-y-4 lg:col-span-8"}>
          {activeResume && (
            <AtsDiagnosticsCard
              scoreBefore={activeResume.ats_score_before}
              scoreAfter={activeResume.ats_score_after}
              breakdown={activeResume.ats_breakdown_after}
              isOptimizing={isOptimizing}
              isBusy={isBusy}
              hasUnsavedChanges={hasUnsavedChanges}
              onOptimizeAts={handleOptimizeAts}
            />
          )}

          <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
            <div className="space-y-3 border-b border-slate-200 px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div
                  className="flex flex-wrap items-center gap-1.5"
                  role="tablist"
                  aria-label="Visualização do currículo adaptado"
                >
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "editor"}
                    onClick={() => setActiveTab("editor")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "editor"
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <FileText className="h-3.5 w-3.5" />
                    <span>Editor</span>
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "preview"}
                    onClick={() => setActiveTab("preview")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "preview"
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <Eye className="h-3.5 w-3.5" />
                    <span>Prévia</span>
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "side-by-side"}
                    onClick={() => setActiveTab("side-by-side")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      activeTab === "side-by-side"
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <Columns2 className="h-3.5 w-3.5" />
                    <span>Lado a Lado</span>
                  </button>
                  <button
                    type="button"
                    role="tab"
                    aria-selected={activeTab === "messages"}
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

                <button
                  type="button"
                  onClick={() => setIsContextCollapsed((prev) => !prev)}
                  className="hidden items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-[11px] font-medium text-slate-700 hover:bg-slate-100 lg:inline-flex"
                >
                  {isContextCollapsed ? (
                    <>
                      <PanelLeftOpen className="h-3.5 w-3.5" />
                      <span>Mostrar painel da vaga</span>
                    </>
                  ) : (
                    <>
                      <PanelLeftClose className="h-3.5 w-3.5" />
                      <span>Expandir área</span>
                    </>
                  )}
                </button>
              </div>

              {activeResume && draftContent && (
                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <label
                      htmlFor="studio-quick-style"
                      className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-600"
                    >
                      <LayoutTemplate className="h-3.5 w-3.5 text-slate-500" />
                      <span>Estilo ATS-Clean:</span>
                    </label>
                    <select
                      id="studio-quick-style"
                      value={currentDraftStyle}
                      disabled={isBusy}
                      onChange={(event) =>
                        handleTemplateStyleChange(event.target.value as ResumeTemplateStyle)
                      }
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 focus:border-slate-500 focus:outline-none disabled:opacity-50"
                    >
                      {RESUME_TEMPLATE_STYLES.map((styleOption) => (
                        <option key={styleOption.value} value={styleOption.value}>
                          {styleOption.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    {activeResume.can_restore_ai_version && (
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => setIsRestoreConfirmOpen(true)}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                        <span>Restaurar versão da IA</span>
                      </button>
                    )}

                    <button
                      type="button"
                      disabled={isBusy}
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
                      href={getTailoredDownloadUrl(activeResume.id, "pdf", downloadNonce)}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>PDF</span>
                    </a>

                    <a
                      href={getTailoredDownloadUrl(activeResume.id, "docx", downloadNonce)}
                      target="_blank"
                      rel="noreferrer noopener"
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                    >
                      <Download className="h-3.5 w-3.5" />
                      <span>DOCX</span>
                    </a>
                  </div>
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
                    Escolha a vaga alvo e seu perfil no painel à esquerda e clique em
                    &quot;Adaptar Currículo e Gerar PDF/DOCX&quot;. A IA gratuita reordenará
                    apenas fatos reais do seu Perfil Mestre sem inventar experiências.
                  </p>
                </div>
              ) : activeTab === "editor" ? (
                <TailoredResumeEditor
                  resumeId={activeResume.id}
                  content={draftContent}
                  masterProfile={activeMasterProfile}
                  onChange={handleDraftContentChange}
                />
              ) : activeTab === "preview" ? (
                <ResumeAtsPreview
                  htmlPreview={activeResume.html_preview}
                  templateStyle={currentDraftStyle}
                  savedTemplateStyle={savedStyle}
                  hasUnsavedChanges={hasUnsavedChanges}
                  isSaving={isSaving}
                  onSaveChanges={handleSaveChanges}
                />
              ) : activeTab === "side-by-side" ? (
                <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
                  <div className="min-w-0 xl:max-h-[760px] xl:overflow-y-auto xl:pr-1">
                    <TailoredResumeEditor
                      resumeId={activeResume.id}
                      content={draftContent}
                      masterProfile={activeMasterProfile}
                      onChange={handleDraftContentChange}
                    />
                  </div>
                  <div className="min-w-0">
                    <ResumeAtsPreview
                      htmlPreview={activeResume.html_preview}
                      templateStyle={currentDraftStyle}
                      savedTemplateStyle={savedStyle}
                      hasUnsavedChanges={hasUnsavedChanges}
                      isSaving={isSaving}
                      compactLayout
                      onSaveChanges={handleSaveChanges}
                    />
                  </div>
                </div>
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

      {isRestoreConfirmOpen && activeResume && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
          role="dialog"
          aria-modal="true"
          aria-labelledby="restore-ai-modal-title"
        >
          <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
              <h3 id="restore-ai-modal-title" className="text-sm font-semibold text-slate-900">
                Restaurar versão original da IA?
              </h3>
              <button
                type="button"
                aria-label="Fechar modal"
                onClick={() => setIsRestoreConfirmOpen(false)}
                disabled={isRestoring}
                className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-40"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="space-y-3 p-5 text-xs text-slate-700">
              <p className="leading-relaxed">
                Esta ação restaura o conteúdo original gerado pela IA para esta versão (resumo,
                competências, experiências e estilo visual), recalculando o Score ATS e os arquivos
                PDF/DOCX.
              </p>
              {hasUnsavedChanges && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 font-medium text-amber-950">
                  Atenção: você possui alterações não salvas no editor que serão descartadas.
                </div>
              )}
              <div className="flex items-center justify-end gap-2 border-t border-slate-100 pt-3">
                <button
                  type="button"
                  onClick={() => setIsRestoreConfirmOpen(false)}
                  disabled={isRestoring}
                  className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  Cancelar
                </button>
                <button
                  type="button"
                  onClick={handleConfirmRestoreAiVersion}
                  disabled={isRestoring}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {isRestoring ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      <span>Restaurando...</span>
                    </>
                  ) : (
                    <>
                      <RotateCcw className="h-3.5 w-3.5" />
                      <span>Confirmar restauração</span>
                    </>
                  )}
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
