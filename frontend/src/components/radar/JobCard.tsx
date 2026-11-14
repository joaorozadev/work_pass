import { memo } from "react";
import {
  BookmarkCheck,
  BookmarkPlus,
  Building2,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  FileSearch,
  MapPin,
  Sparkles,
  Target,
} from "lucide-react";
import {
  JOB_SOURCE_LABELS,
  WORK_MODEL_LABELS,
  formatSeniorityLabel,
  type JobPostingRead,
} from "../../types/jobPosting";
import { formatDateTimeBRT } from "../../utils/date";
import { isSafeHttpUrl } from "../../utils/url";

interface JobCardProps {
  job: JobPostingRead;
  isBusyAction: boolean;
  onOpenDetail: (job: JobPostingRead) => void;
  onSaveToKanban: (jobId: string) => void;
  onToggleHidden: (job: JobPostingRead) => void;
  onOpenStudio?: (jobId: string) => void;
}

function getScoreBadgeClasses(score: number): string {
  if (score >= 75) {
    return "border-emerald-200 bg-emerald-50 text-emerald-800";
  }
  if (score >= 50) {
    return "border-amber-200 bg-amber-50 text-amber-800";
  }
  return "border-slate-200 bg-slate-100 text-slate-700";
}

export const JobCard = memo(function JobCard({
  job,
  isBusyAction,
  onOpenDetail,
  onSaveToKanban,
  onToggleHidden,
  onOpenStudio,
}: JobCardProps) {
  const matched = job.ats_breakdown.matched_skills ?? [];
  const missing = job.ats_breakdown.missing_skills ?? [];
  const isHttpUrl = isSafeHttpUrl(job.url);

  return (
    <article
      className={`rounded-xl border bg-white p-5 shadow-xs transition ${
        job.is_hidden
          ? "border-dashed border-slate-300 opacity-75"
          : "border-slate-200 hover:border-slate-300"
      }`}
    >
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-slate-900 px-2 py-0.5 text-[11px] font-semibold text-white">
              {JOB_SOURCE_LABELS[job.source]}
            </span>
            <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
              {WORK_MODEL_LABELS[job.work_model]}
            </span>
            {job.seniority && (
              <span className="rounded-md border border-slate-200 bg-white px-2 py-0.5 text-[11px] font-medium text-slate-700">
                {formatSeniorityLabel(job.seniority)}
              </span>
            )}
            {job.salary_range && (
              <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                {job.salary_range}
              </span>
            )}
            {job.is_hidden && (
              <span className="rounded-md bg-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                Oculta
              </span>
            )}
          </div>

          <button
            type="button"
            onClick={() => onOpenDetail(job)}
            className="block text-left text-base font-semibold text-slate-900 hover:text-slate-700 hover:underline"
          >
            {job.title}
          </button>

          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
            <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
              <Building2 className="h-3.5 w-3.5 text-slate-400" />
              {job.company_name}
            </span>
            {job.location && (
              <span className="inline-flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                {job.location}
              </span>
            )}
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3.5 w-3.5 text-slate-400" />
              Coletada em {formatDateTimeBRT(job.scraped_at)}
            </span>
          </div>

          {(matched.length > 0 || missing.length > 0) && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              {matched.slice(0, 5).map((skill) => (
                <span
                  key={`match-${skill}`}
                  className="rounded-md border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800"
                >
                  {skill}
                </span>
              ))}
              {missing.slice(0, 3).map((skill) => (
                <span
                  key={`miss-${skill}`}
                  className="rounded-md border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800"
                >
                  Falta: {skill}
                </span>
              ))}
              {missing.length > 3 && (
                <span className="text-[11px] text-slate-500">
                  +{missing.length - 3} lacunas
                </span>
              )}
            </div>
          )}
        </div>

        <div className="flex shrink-0 flex-col items-stretch gap-3 lg:w-56 lg:items-end">
          <div
            className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 lg:w-full ${getScoreBadgeClasses(
              job.ats_score,
            )}`}
          >
            <div className="flex items-center gap-1.5 text-xs font-medium">
              <Target className="h-4 w-4" />
              <span>Score ATS</span>
            </div>
            <span className="text-lg font-bold tabular-nums">{job.ats_score}%</span>
          </div>

          <div className="flex flex-wrap items-center gap-2 lg:w-full lg:justify-end">
            <button
              type="button"
              onClick={() => onOpenDetail(job)}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              <FileSearch className="h-3.5 w-3.5" />
              <span>Detalhes ATS</span>
            </button>

            {onOpenStudio && (
              <button
                type="button"
                onClick={() => onOpenStudio(job.id)}
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-800 hover:bg-slate-100"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>Adaptar CV</span>
              </button>
            )}

            <button
              type="button"
              disabled={isBusyAction || job.is_saved_application}
              onClick={() => onSaveToKanban(job.id)}
              className={`inline-flex flex-1 items-center justify-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                job.is_saved_application
                  ? "border border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
              }`}
            >
              {job.is_saved_application ? (
                <>
                  <BookmarkCheck className="h-3.5 w-3.5" />
                  <span>Salva no Kanban</span>
                </>
              ) : (
                <>
                  <BookmarkPlus className="h-3.5 w-3.5" />
                  <span>Salvar Vaga</span>
                </>
              )}
            </button>
          </div>

          <div className="flex items-center justify-end gap-3 text-xs text-slate-500">
            <button
              type="button"
              disabled={isBusyAction}
              onClick={() => onToggleHidden(job)}
              className="inline-flex items-center gap-1 hover:text-slate-900 disabled:opacity-50"
            >
              {job.is_hidden ? (
                <>
                  <Eye className="h-3.5 w-3.5" />
                  <span>Reexibir</span>
                </>
              ) : (
                <>
                  <EyeOff className="h-3.5 w-3.5" />
                  <span>Ocultar</span>
                </>
              )}
            </button>

            {isHttpUrl && (
              <a
                href={job.url}
                target="_blank"
                rel="noreferrer noopener"
                className="inline-flex items-center gap-1 text-slate-600 hover:text-slate-900"
              >
                <ExternalLink className="h-3.5 w-3.5" />
                <span>Abrir Original</span>
              </a>
            )}
          </div>
        </div>
      </div>
    </article>
  );
});
