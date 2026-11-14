import {
  AlertTriangle,
  BookmarkCheck,
  BookmarkPlus,
  Building2,
  CheckCircle2,
  ExternalLink,
  MapPin,
  ShieldCheck,
  Sparkles,
  Target,
  X,
} from "lucide-react";
import {
  JOB_SOURCE_LABELS,
  WORK_MODEL_LABELS,
  formatSeniorityLabel,
  type JobPostingRead,
} from "../../types/jobPosting";
import { formatDateTimeBRT } from "../../utils/date";
import { isSafeHttpUrl } from "../../utils/url";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface JobDetailDrawerProps {
  job: JobPostingRead | null;
  isBusyAction: boolean;
  onClose: () => void;
  onSaveToKanban: (jobId: string) => void;
  onOpenStudio?: (jobId: string) => void;
}

function ScoreMetricBar({
  label,
  weight,
  value,
}: {
  label: string;
  weight: string;
  value: number;
}) {
  const safeValue = Math.max(0, Math.min(100, Math.round(value)));
  return (
    <div>
      <div className="mb-1 flex items-center justify-between text-xs">
        <span className="font-medium text-slate-700">
          {label} <span className="text-slate-400">({weight})</span>
        </span>
        <span className="font-semibold text-slate-900 tabular-nums">{safeValue}%</span>
      </div>
      <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
        <div
          className="h-full rounded-full bg-slate-900 transition-all"
          style={{ width: `${safeValue}%` }}
        />
      </div>
    </div>
  );
}

export function JobDetailDrawer({
  job,
  isBusyAction,
  onClose,
  onSaveToKanban,
  onOpenStudio,
}: JobDetailDrawerProps) {
  useEscapeKey(Boolean(job), onClose);

  if (!job) {
    return null;
  }

  const breakdown = job.ats_breakdown;
  const matched = breakdown.matched_skills ?? [];
  const missing = breakdown.missing_skills ?? [];
  const recommendations = breakdown.recommendations ?? [];
  const isHttpUrl = isSafeHttpUrl(job.url);

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/50"
      role="dialog"
      aria-modal="true"
      aria-labelledby="job-drawer-title"
    >
      <div className="flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-5">
          <div>
            <div className="mb-2 flex flex-wrap items-center gap-2">
              <span className="rounded bg-slate-900 px-2 py-0.5 text-[11px] font-semibold text-white">
                {JOB_SOURCE_LABELS[job.source]}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                {WORK_MODEL_LABELS[job.work_model]}
              </span>
              {job.seniority && (
                <span className="rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                  {formatSeniorityLabel(job.seniority)}
                </span>
              )}
            </div>
            <h2 id="job-drawer-title" className="text-lg font-semibold text-slate-900">
              {job.title}
            </h2>
            <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
              <span className="inline-flex items-center gap-1 font-medium text-slate-800">
                <Building2 className="h-3.5 w-3.5 text-slate-400" />
                {job.company_name}
              </span>
              {job.location && (
                <span className="inline-flex items-center gap-1">
                  <MapPin className="h-3.5 w-3.5 text-slate-400" />
                  {job.location}
                </span>
              )}
              <span>Coletada em {formatDateTimeBRT(job.scraped_at)}</span>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar detalhes da vaga"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          <section className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Target className="h-5 w-5 text-slate-800" />
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Auditoria do Score ATS Determinístico
                  </h3>
                  <p className="text-xs text-slate-500">
                    Perfil avaliado:{" "}
                    <strong className="text-slate-700">
                      {breakdown.profile_name ?? "Nenhum perfil ativo"}
                    </strong>
                  </p>
                </div>
              </div>
              <span className="rounded-lg bg-slate-900 px-3 py-1.5 text-base font-bold text-white tabular-nums">
                {job.ats_score}%
              </span>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <ScoreMetricBar
                label="Hard Skills"
                weight="45%"
                value={breakdown.hard_skills_score ?? 0}
              />
              <ScoreMetricBar
                label="Cargo e Senioridade"
                weight="25%"
                value={breakdown.title_match_score ?? 0}
              />
              <ScoreMetricBar
                label="Domínio Técnico"
                weight="20%"
                value={breakdown.domain_keywords_score ?? 0}
              />
              <ScoreMetricBar
                label="Estrutura do Perfil"
                weight="10%"
                value={breakdown.structure_score ?? 0}
              />
            </div>

            <div className="mt-4 grid grid-cols-1 gap-4 border-t border-slate-200 pt-4 sm:grid-cols-2">
              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Competências Atendidas ({matched.length})</span>
                </p>
                {matched.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {matched.map((skill) => (
                      <span
                        key={skill}
                        className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    Nenhuma habilidade exata encontrada neste perfil.
                  </p>
                )}
              </div>

              <div>
                <p className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-amber-800">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  <span>Lacunas Identificadas ({missing.length})</span>
                </p>
                {missing.length > 0 ? (
                  <div className="flex flex-wrap gap-1.5">
                    {missing.map((skill) => (
                      <span
                        key={skill}
                        className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">Nenhuma lacuna técnica detectada.</p>
                )}
              </div>
            </div>

            {recommendations.length > 0 && (
              <div className="mt-4 rounded-lg border border-slate-200 bg-white p-3">
                <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                  <ShieldCheck className="h-3.5 w-3.5 text-slate-600" />
                  <span>Recomendações (Anti-Alucinação)</span>
                </p>
                <ul className="list-disc space-y-1 pl-4 text-xs text-slate-600">
                  {recommendations.map((rec, index) => (
                    <li key={index}>{rec}</li>
                  ))}
                </ul>
              </div>
            )}
          </section>

          <section>
            <h3 className="mb-2 text-sm font-semibold text-slate-900">
              Descrição Completa da Vaga
            </h3>
            <div className="rounded-xl border border-slate-200 bg-white p-4 text-sm leading-relaxed whitespace-pre-line text-slate-700">
              {job.description_raw}
            </div>
          </section>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-6 py-4">
          {isHttpUrl ? (
            <a
              href={job.url}
              target="_blank"
              rel="noreferrer noopener"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              <span>Abrir no Portal Original</span>
            </a>
          ) : (
            <span className="text-xs text-slate-500">Vaga capturada por texto colado</span>
          )}

          <div className="flex flex-wrap items-center gap-2">
            {onOpenStudio && (
              <button
                type="button"
                onClick={() => onOpenStudio(job.id)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-100"
              >
                <Sparkles className="h-4 w-4" />
                <span>Adaptar CV no Estúdio</span>
              </button>
            )}

            <button
              type="button"
              disabled={isBusyAction || job.is_saved_application}
              onClick={() => onSaveToKanban(job.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-semibold transition ${
                job.is_saved_application
                  ? "border border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
              }`}
            >
              {job.is_saved_application ? (
                <>
                  <BookmarkCheck className="h-4 w-4" />
                  <span>Salva no Kanban (Salvas)</span>
                </>
              ) : (
                <>
                  <BookmarkPlus className="h-4 w-4" />
                  <span>Salvar Vaga no Kanban</span>
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
