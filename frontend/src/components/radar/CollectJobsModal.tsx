import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { AlertCircle, CheckCircle2, Globe, Loader2, Play, X } from "lucide-react";
import { collectJobs } from "../../services/jobs";
import {
  COLLECTABLE_SOURCES,
  JOB_SOURCE_LABELS,
  WORK_MODEL_LABELS,
  type JobCollectReport,
  type JobSource,
  type WorkModel,
} from "../../types/jobPosting";
import type { MasterProfileRead } from "../../types/masterProfile";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface CollectJobsModalProps {
  isOpen: boolean;
  profiles: MasterProfileRead[];
  selectedProfileId: string | null;
  onClose: () => void;
  onCompleted: (report: JobCollectReport) => void;
}

export function CollectJobsModal({
  isOpen,
  profiles,
  selectedProfileId,
  onClose,
  onCompleted,
}: CollectJobsModalProps) {
  const [termsText, setTermsText] = useState("Python Backend, Engenheiro de Dados");
  const [selectedSources, setSelectedSources] = useState<JobSource[]>([
    "GUPY",
    "LINKEDIN",
    "INDEED",
    "PROGRAMATHOR",
    "VAGAS_COM",
    "INHIRE",
  ]);
  const [workModel, setWorkModel] = useState<WorkModel | "">("");
  const [resultsPerSource, setResultsPerSource] = useState(10);
  const [isRunning, setIsRunning] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [report, setReport] = useState<JobCollectReport | null>(null);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    const justOpened = isOpen && !wasOpenRef.current;
    wasOpenRef.current = isOpen;
    if (!justOpened) {
      return;
    }
    const roles = profiles
      .map((item) => item.target_role?.trim())
      .filter((role): role is string => Boolean(role));
    if (roles.length > 0) {
      setTermsText(Array.from(new Set(roles)).slice(0, 4).join(", "));
    }
  }, [isOpen, profiles]);

  const handleClose = useCallback(() => {
    if (isRunning) {
      return;
    }
    setReport(null);
    setErrorMessage(null);
    onClose();
  }, [isRunning, onClose]);

  useEscapeKey(isOpen && !isRunning, handleClose);

  if (!isOpen) {
    return null;
  }

  function toggleSource(source: JobSource) {
    setSelectedSources((prev) =>
      prev.includes(source) ? prev.filter((item) => item !== source) : [...prev, source],
    );
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    const terms = termsText
      .split(",")
      .map((t) => t.trim())
      .filter(Boolean);

    if (terms.length === 0) {
      setErrorMessage("Informe ao menos um termo de busca separado por vírgula.");
      return;
    }
    if (selectedSources.length === 0) {
      setErrorMessage("Selecione ao menos um portal brasileiro.");
      return;
    }

    setIsRunning(true);
    setErrorMessage(null);
    try {
      const result = await collectJobs({
        search_terms: terms.slice(0, 6),
        sources: selectedSources,
        location: "Brazil",
        work_model: workModel || null,
        results_per_source: resultsPerSource,
        profile_id: selectedProfileId,
      });
      setReport(result);
      onCompleted(result);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Erro ao executar busca nos portais.",
      );
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="collect-modal-title"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Globe className="h-4 w-4" />
            </div>
            <div>
              <h2 id="collect-modal-title" className="text-base font-semibold text-slate-900">
                Buscar Vagas nos Portais do Brasil
              </h2>
              <p className="text-xs text-slate-500">
                Execução local com deduplicação e Score ATS determinístico (custo zero).
              </p>
            </div>
          </div>

          <button
            type="button"
            disabled={isRunning}
            onClick={handleClose}
            aria-label="Fechar modal de coleta"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="collect-terms-input" className="block text-xs font-medium text-slate-700">
              Termos de busca (separados por vírgula, máx. 6)
            </label>
            <input
              id="collect-terms-input"
              type="text"
              value={termsText}
              onChange={(e) => setTermsText(e.target.value)}
              placeholder="Ex.: Python Backend, Engenheiro de Dados, FastAPI"
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <p className="mb-2 text-xs font-medium text-slate-700">Portais selecionados</p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {COLLECTABLE_SOURCES.map((src) => {
                const checked = selectedSources.includes(src);
                return (
                  <label
                    key={src}
                    className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition ${
                      checked
                        ? "border-slate-900 bg-slate-900 text-white"
                        : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    <input
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleSource(src)}
                      className="sr-only"
                    />
                    <span>{JOB_SOURCE_LABELS[src]}</span>
                  </label>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="collect-work-model" className="block text-xs font-medium text-slate-700">
                Filtrar modalidade na coleta
              </label>
              <select
                id="collect-work-model"
                value={workModel}
                onChange={(e) => setWorkModel(e.target.value as WorkModel | "")}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              >
                <option value="">Todas as modalidades</option>
                <option value="REMOTE">{WORK_MODEL_LABELS.REMOTE}</option>
                <option value="HYBRID">{WORK_MODEL_LABELS.HYBRID}</option>
                <option value="ONSITE">{WORK_MODEL_LABELS.ONSITE}</option>
              </select>
            </div>

            <div>
              <label htmlFor="collect-results-per-source" className="block text-xs font-medium text-slate-700">
                Vagas por termo / portal
              </label>
              <select
                id="collect-results-per-source"
                value={resultsPerSource}
                onChange={(e) => setResultsPerSource(Number(e.target.value))}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              >
                <option value={5}>5 vagas (rápido)</option>
                <option value={10}>10 vagas (recomendado)</option>
                <option value={15}>15 vagas</option>
                <option value={20}>20 vagas (completo)</option>
              </select>
            </div>
          </div>

          {errorMessage && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          {report && (
            <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div className="flex items-center justify-between text-xs font-semibold text-slate-900">
                <span className="inline-flex items-center gap-1.5 text-emerald-700">
                  <CheckCircle2 className="h-4 w-4" />
                  Coleta concluída
                </span>
                <span>
                  {report.total_inserted} novas | {report.total_duplicates_skipped} duplicadas
                </span>
              </div>

              <div className="divide-y divide-slate-200 rounded-lg border border-slate-200 bg-white text-xs">
                {report.sources.map((src) => (
                  <div
                    key={src.source}
                    className="flex items-center justify-between gap-2 px-3 py-2"
                  >
                    <span className="font-medium text-slate-800">
                      {JOB_SOURCE_LABELS[src.source]}
                    </span>
                    {src.error ? (
                      <span className="max-w-xs truncate text-rose-600" title={src.error}>
                        Falha: {src.error}
                      </span>
                    ) : (
                      <span className="text-slate-600">
                        {src.fetched} encontradas /{" "}
                        <strong className="text-slate-900">{src.inserted} novas</strong>
                      </span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 border-t border-slate-200 pt-4">
            <button
              type="button"
              disabled={isRunning}
              onClick={handleClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Fechar
            </button>
            <button
              type="submit"
              disabled={isRunning}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isRunning ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Buscando nos portais...</span>
                </>
              ) : (
                <>
                  <Play className="h-3.5 w-3.5" />
                  <span>Iniciar Busca Agora</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
