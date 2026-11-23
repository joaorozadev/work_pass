import { useCallback, useEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Clock,
  Link2,
  Loader2,
  Radar,
  Search,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { CollectJobsModal } from "../components/radar/CollectJobsModal";
import { JobCard } from "../components/radar/JobCard";
import { JobDetailDrawer } from "../components/radar/JobDetailDrawer";
import { ManualCaptureModal } from "../components/radar/ManualCaptureModal";
import { RadarFilterBar } from "../components/radar/RadarFilterBar";
import { isAbortError } from "../services/api";
import {
  getCollectorStatus,
  getJobDetail,
  listJobs,
  rescoreJobs,
  saveJobToApplication,
  updateJobVisibility,
  type JobListFilters,
} from "../services/jobs";
import { listMasterProfiles } from "../services/masterProfiles";
import type {
  CollectorStatusResponse,
  JobCollectReport,
  JobPostingRead,
} from "../types/jobPosting";
import type { MasterProfileRead } from "../types/masterProfile";
import { formatDateTimeBRT } from "../utils/date";

const PAGE_LIMIT = 20;

const DEFAULT_FILTERS: JobListFilters = {
  source: "",
  work_model: "",
  seniority: "",
  state: "",
  posted_days: null,
  saved_status: "all",
  has_salary: false,
  sort_by: "score_desc",
  min_score: 0,
  search: "",
  include_hidden: false,
  limit: PAGE_LIMIT,
  offset: 0,
};

interface RadarPageProps {
  onOpenStudio?: (jobId: string) => void;
}

export function RadarPage({ onOpenStudio }: RadarPageProps = {}) {
  const [profiles, setProfiles] = useState<MasterProfileRead[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string | null>(null);
  const [filters, setFilters] = useState<JobListFilters>(DEFAULT_FILTERS);
  const [jobs, setJobs] = useState<JobPostingRead[]>([]);
  const [totalJobs, setTotalJobs] = useState(0);
  const [evaluatedProfileName, setEvaluatedProfileName] = useState<string | null>(null);
  const [collectorStatus, setCollectorStatus] =
    useState<CollectorStatusResponse | null>(null);

  const [isProfilesReady, setIsProfilesReady] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const [isRescoring, setIsRescoring] = useState(false);
  const [busyJobId, setBusyJobId] = useState<string | null>(null);
  const [activeDetailJob, setActiveDetailJob] = useState<JobPostingRead | null>(null);
  const [isCollectOpen, setIsCollectOpen] = useState(false);
  const [isCaptureOpen, setIsCaptureOpen] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const isMountedRef = useRef(true);
  const jobsAbortRef = useRef<AbortController | null>(null);
  const jobsRequestSeqRef = useRef(0);
  const detailAbortRef = useRef<AbortController | null>(null);
  const detailRequestSeqRef = useRef(0);

  useEffect(() => {
    isMountedRef.current = true;
    const controller = new AbortController();

    Promise.all([
      listMasterProfiles(controller.signal),
      getCollectorStatus(controller.signal),
    ])
      .then(([loadedProfiles, statusData]) => {
        if (!isMountedRef.current || controller.signal.aborted) {
          return;
        }
        setProfiles(loadedProfiles);
        setCollectorStatus(statusData);
        if (loadedProfiles.length > 0) {
          const preferred =
            loadedProfiles.find((item) => item.is_default) ?? loadedProfiles[0];
          setSelectedProfileId(preferred.id);
        }
      })
      .catch((err: unknown) => {
        if (isMountedRef.current && !isAbortError(err)) {
          setFeedback({
            kind: "error",
            text:
              err instanceof Error
                ? err.message
                : "Erro ao carregar perfis e status do coletor.",
          });
        }
      })
      .finally(() => {
        if (isMountedRef.current && !controller.signal.aborted) {
          setIsProfilesReady(true);
        }
      });

    return () => {
      isMountedRef.current = false;
      controller.abort();
      jobsAbortRef.current?.abort();
      detailAbortRef.current?.abort();
    };
  }, []);

  const loadJobs = useCallback(async () => {
    jobsAbortRef.current?.abort();
    const controller = new AbortController();
    jobsAbortRef.current = controller;
    const requestSeq = ++jobsRequestSeqRef.current;

    setIsLoading(true);
    try {
      const response = await listJobs(
        {
          ...filters,
          profile_id: selectedProfileId,
          limit: PAGE_LIMIT,
        },
        controller.signal,
      );
      if (!isMountedRef.current || requestSeq !== jobsRequestSeqRef.current) {
        return;
      }
      setJobs(response.items);
      setTotalJobs(response.total);
      setEvaluatedProfileName(response.evaluated_profile_name);
    } catch (err: unknown) {
      if (isAbortError(err) || !isMountedRef.current || requestSeq !== jobsRequestSeqRef.current) {
        return;
      }
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Falha ao listar vagas do Radar.",
      });
    } finally {
      if (isMountedRef.current && requestSeq === jobsRequestSeqRef.current) {
        setIsLoading(false);
      }
    }
  }, [filters, selectedProfileId]);

  useEffect(() => {
    if (!isProfilesReady) {
      return;
    }
    const timer = window.setTimeout(() => {
      void loadJobs();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [isProfilesReady, loadJobs]);

  async function refreshCollectorStatus() {
    try {
      const statusData = await getCollectorStatus();
      if (isMountedRef.current) {
        setCollectorStatus(statusData);
      }
    } catch {
      // Status nao bloqueia o uso da listagem
    }
  }

  async function handleRescoreDatabase() {
    setIsRescoring(true);
    setFeedback(null);
    try {
      const res = await rescoreJobs(selectedProfileId);
      if (!isMountedRef.current) {
        return;
      }
      setFeedback({
        kind: "success",
        text: `Scores ATS persistidos recalculados (${res.updated_count} vagas) usando o perfil ${res.profile_name ?? "Selecionado"}.`,
      });
      await loadJobs();
    } catch (err: unknown) {
      if (isMountedRef.current) {
        setFeedback({
          kind: "error",
          text:
            err instanceof Error
              ? err.message
              : "Erro ao recalcular scores das vagas.",
        });
      }
    } finally {
      if (isMountedRef.current) {
        setIsRescoring(false);
      }
    }
  }

  const handleOpenDetail = useCallback(
    async (job: JobPostingRead) => {
      detailAbortRef.current?.abort();
      const controller = new AbortController();
      detailAbortRef.current = controller;
      const requestSeq = ++detailRequestSeqRef.current;

      setActiveDetailJob(job);
      try {
        const fresh = await getJobDetail(job.id, selectedProfileId, controller.signal);
        if (!isMountedRef.current || requestSeq !== detailRequestSeqRef.current) {
          return;
        }
        setActiveDetailJob(fresh);
      } catch (err: unknown) {
        if (isAbortError(err)) {
          return;
        }
        // Mantem resumo ja carregado caso falhe
      }
    },
    [selectedProfileId],
  );

  const handleCloseDetail = useCallback(() => {
    detailAbortRef.current?.abort();
    detailRequestSeqRef.current += 1;
    setActiveDetailJob(null);
  }, []);

  const handleSaveToKanban = useCallback(
    async (jobId: string) => {
      setBusyJobId(jobId);
      setFeedback(null);
      try {
        const result = await saveJobToApplication(jobId, selectedProfileId);
        if (!isMountedRef.current) {
          return;
        }
        setFeedback({
          kind: "success",
          text: result.already_existed
            ? "Esta vaga já estava vinculada à coluna Salvas do Kanban."
            : "Vaga adicionada à coluna Salvas do Painel Kanban.",
        });
        setJobs((prev) =>
          prev.map((item) =>
            item.id === jobId
              ? {
                  ...item,
                  is_saved_application: true,
                  application_id: result.application_id,
                }
              : item,
          ),
        );
        setActiveDetailJob((prev) =>
          prev && prev.id === jobId
            ? {
                ...prev,
                is_saved_application: true,
                application_id: result.application_id,
              }
            : prev,
        );
      } catch (err: unknown) {
        if (isMountedRef.current) {
          setFeedback({
            kind: "error",
            text: err instanceof Error ? err.message : "Erro ao salvar vaga no Kanban.",
          });
        }
      } finally {
        if (isMountedRef.current) {
          setBusyJobId(null);
        }
      }
    },
    [selectedProfileId],
  );

  const handleToggleHidden = useCallback(
    async (job: JobPostingRead) => {
      setBusyJobId(job.id);
      setFeedback(null);
      try {
        await updateJobVisibility(job.id, !job.is_hidden);
        if (isMountedRef.current) {
          await loadJobs();
        }
      } catch (err: unknown) {
        if (isMountedRef.current) {
          setFeedback({
            kind: "error",
            text:
              err instanceof Error
                ? err.message
                : "Erro ao atualizar visibilidade da vaga.",
          });
        }
      } finally {
        if (isMountedRef.current) {
          setBusyJobId(null);
        }
      }
    },
    [loadJobs],
  );

  function handleCollectCompleted(report: JobCollectReport) {
    setFeedback({
      kind: "success",
      text: `Busca finalizada: ${report.total_inserted} novas vagas inseridas (${report.total_duplicates_skipped} duplicadas ignoradas).`,
    });
    void refreshCollectorStatus();
    void loadJobs();
  }

  function handleManualCaptured(created: JobPostingRead) {
    setIsCaptureOpen(false);
    setFeedback({
      kind: "success",
      text: `Vaga '${created.title}' capturada com Score ATS ${created.ats_score}%.`,
    });
    setActiveDetailJob(created);
    void loadJobs();
  }

  const currentOffset = filters.offset ?? 0;
  const currentPage = Math.floor(currentOffset / PAGE_LIMIT) + 1;
  const totalPages = Math.max(1, Math.ceil(totalJobs / PAGE_LIMIT));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
          <div className="flex items-center gap-2 font-medium text-slate-800">
            <Radar className="h-4 w-4 text-slate-900" />
            <span>
              {totalJobs} {totalJobs === 1 ? "vaga listada" : "vagas listadas"}
            </span>
            {evaluatedProfileName && (
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                Perfil: {evaluatedProfileName}
              </span>
            )}
          </div>

          {collectorStatus && (
            <span className="inline-flex items-center gap-1.5 text-slate-500">
              <Clock className="h-3.5 w-3.5" />
              {collectorStatus.scheduler_enabled
                ? `Agendamento automático a cada ${collectorStatus.interval_hours}h`
                : "Agendamento automático pausado"}
              {collectorStatus.last_run_at &&
                ` | Última coleta: ${formatDateTimeBRT(collectorStatus.last_run_at)}`}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setIsCaptureOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
          >
            <Link2 className="h-4 w-4" />
            <span>Capturar Vaga por Link/Texto</span>
          </button>

          <button
            type="button"
            onClick={() => setIsCollectOpen(true)}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Search className="h-4 w-4" />
            <span>Buscar Vagas Agora</span>
          </button>
        </div>
      </div>

      <FeedbackBanner feedback={feedback} />

      <RadarFilterBar
        filters={filters}
        profiles={profiles}
        selectedProfileId={selectedProfileId}
        isBusy={isLoading}
        isRescoring={isRescoring}
        onFiltersChange={setFilters}
        onProfileChange={(id) => {
          setSelectedProfileId(id);
          setFilters((prev) => ({ ...prev, offset: 0 }));
        }}
        onRescoreDatabase={handleRescoreDatabase}
        onResetFilters={() => setFilters(DEFAULT_FILTERS)}
      />

      {isLoading ? (
        <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-14 text-sm text-slate-600">
          <Loader2 className="h-5 w-5 animate-spin text-slate-700" />
          <span>Avaliando e carregando vagas ranqueadas...</span>
        </div>
      ) : jobs.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <Radar className="mx-auto h-8 w-8 text-slate-400" />
          <h3 className="mt-3 text-sm font-semibold text-slate-900">
            Nenhuma vaga encontrada com os filtros atuais
          </h3>
          <p className="mt-1 text-xs text-slate-600">
            Inicie uma busca automática nos portais brasileiros ou cole um link manualmente.
          </p>
          <div className="mt-4 flex flex-wrap items-center justify-center gap-2">
            <button
              type="button"
              onClick={() => setIsCollectOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <Search className="h-3.5 w-3.5" />
              <span>Buscar Vagas Agora</span>
            </button>
            <button
              type="button"
              onClick={() => setIsCaptureOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <Link2 className="h-3.5 w-3.5" />
              <span>Capturar por Link/Texto</span>
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {jobs.map((job) => (
            <JobCard
              key={job.id}
              job={job}
              isBusyAction={busyJobId === job.id}
              onOpenDetail={handleOpenDetail}
              onSaveToKanban={handleSaveToKanban}
              onToggleHidden={handleToggleHidden}
              onOpenStudio={onOpenStudio}
            />
          ))}
        </div>
      )}

      {totalJobs > PAGE_LIMIT && (
        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600">
          <span>
            Página {currentPage} de {totalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={currentOffset === 0}
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  offset: Math.max(0, (prev.offset ?? 0) - PAGE_LIMIT),
                }))
              }
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              <span>Anterior</span>
            </button>
            <button
              type="button"
              disabled={currentOffset + PAGE_LIMIT >= totalJobs}
              onClick={() =>
                setFilters((prev) => ({
                  ...prev,
                  offset: (prev.offset ?? 0) + PAGE_LIMIT,
                }))
              }
              className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              <span>Próxima</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}

      <JobDetailDrawer
        job={activeDetailJob}
        isBusyAction={Boolean(activeDetailJob && busyJobId === activeDetailJob.id)}
        onClose={handleCloseDetail}
        onSaveToKanban={handleSaveToKanban}
        onOpenStudio={
          onOpenStudio
            ? (jobId) => {
                handleCloseDetail();
                onOpenStudio(jobId);
              }
            : undefined
        }
      />

      <CollectJobsModal
        isOpen={isCollectOpen}
        profiles={profiles}
        selectedProfileId={selectedProfileId}
        onClose={() => setIsCollectOpen(false)}
        onCompleted={handleCollectCompleted}
      />

      <ManualCaptureModal
        isOpen={isCaptureOpen}
        selectedProfileId={selectedProfileId}
        onClose={() => setIsCaptureOpen(false)}
        onCaptured={handleManualCaptured}
      />
    </div>
  );
}
