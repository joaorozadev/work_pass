import { memo } from "react";
import { useSortable } from "@dnd-kit/sortable";
import {
  Building2,
  CalendarClock,
  Clock,
  Download,
  GripVertical,
  Mail,
  Target,
  UserCheck,
} from "lucide-react";
import { getTailoredDownloadUrl } from "../../services/tailor";
import type { ApplicationCardRead } from "../../types/application";
import { getColumnForStatus, getStatusLabel } from "../../utils/applicationStatus";
import { formatDateBRT } from "../../utils/date";
import { getDeadlineUrgency, getStalledDays } from "./KanbanKpiBar";

interface KanbanCardProps {
  card: ApplicationCardRead;
  onOpenDetail: (applicationId: string) => void;
  isOverlay?: boolean;
}

export const KanbanCard = memo(function KanbanCard({
  card,
  onOpenDetail,
  isOverlay = false,
}: KanbanCardProps) {
  const columnId = getColumnForStatus(card.status);
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
    isDragging,
  } = useSortable({
    id: card.id,
    disabled: isOverlay,
    data: {
      type: "card",
      columnId,
      card,
    },
  });

  const style = {
    transform: transform
      ? `translate3d(${Math.round(transform.x)}px, ${Math.round(transform.y)}px, 0)`
      : undefined,
    transition,
  };

  const displayScore = card.latest_ats_score_after ?? card.job_ats_score;
  const deadlineUrgency = getDeadlineUrgency(card.next_action_date, card.status);
  const stalledDays = getStalledDays(card.last_status_change_at, card.status);

  const deadlineClasses =
    deadlineUrgency === "overdue"
      ? "rounded-md border border-rose-200 bg-rose-50 px-2 py-1 text-[10px] font-medium text-rose-800"
      : deadlineUrgency === "soon"
        ? "rounded-md border border-amber-200 bg-amber-50 px-2 py-1 text-[10px] font-medium text-amber-800"
        : "text-[10px] text-slate-600";

  const deadlinePrefix =
    deadlineUrgency === "overdue"
      ? "Prazo vencido:"
      : deadlineUrgency === "soon"
        ? "Prazo em breve:"
        : "Prazo:";

  return (
    <div
      ref={isOverlay ? undefined : setNodeRef}
      style={isOverlay ? undefined : style}
      className={`group rounded-xl border bg-white p-3 transition ${
        isDragging
          ? "border-slate-400 opacity-40 shadow-md"
          : isOverlay
            ? "rotate-1 border-slate-400 shadow-xl"
            : "border-slate-200 shadow-xs hover:border-slate-300"
      }`}
    >
      <div className="flex items-start justify-between gap-2">
        <button
          type="button"
          onClick={() => onOpenDetail(card.id)}
          className="min-w-0 flex-1 text-left"
        >
          <p className="line-clamp-2 text-xs font-semibold text-slate-900 group-hover:underline">
            {card.role_title}
          </p>
          <p className="mt-1 flex items-center gap-1 text-[11px] font-medium text-slate-600">
            <Building2 className="h-3 w-3 shrink-0 text-slate-400" />
            <span className="truncate">{card.company_name}</span>
          </p>
        </button>

        <button
          type="button"
          aria-label={`Arrastar ${card.role_title}`}
          {...(isOverlay ? {} : attributes)}
          {...(isOverlay ? {} : listeners)}
          className="cursor-grab rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700 active:cursor-grabbing"
        >
          <GripVertical className="h-4 w-4" />
        </button>
      </div>

      <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
        {card.master_profile_name && (
          <span
            title={`Perfil vinculado: ${card.master_profile_name}`}
            className="inline-flex max-w-full items-center gap-1 rounded border border-indigo-200 bg-indigo-50/70 px-1.5 py-0.5 text-[10px] font-medium text-indigo-800"
          >
            <UserCheck className="h-2.5 w-2.5 shrink-0" />
            <span className="truncate">{card.master_profile_name}</span>
          </span>
        )}
        {card.platform && (
          <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
            {card.platform}
          </span>
        )}
        {card.status === "WITHDRAWN" && (
          <span className="rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
            {getStatusLabel(card.status)}
          </span>
        )}
        {displayScore !== null && displayScore !== undefined && (
          <span className="inline-flex items-center gap-0.5 rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800 tabular-nums">
            <Target className="h-2.5 w-2.5" />
            <span>{displayScore}%</span>
          </span>
        )}
        {card.email_events_count > 0 && (
          <span className="inline-flex items-center gap-0.5 rounded border border-sky-200 bg-sky-50 px-1.5 py-0.5 text-[10px] font-medium text-sky-800">
            <Mail className="h-2.5 w-2.5" />
            <span>{card.email_events_count}</span>
          </span>
        )}
        {stalledDays !== null && (
          <span
            title="Sem movimentação de etapa há mais de 7 dias"
            className="inline-flex items-center gap-0.5 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-medium text-slate-600 tabular-nums"
          >
            <Clock className="h-2.5 w-2.5 shrink-0 text-slate-500" />
            <span>Parado há {stalledDays}d</span>
          </span>
        )}
      </div>

      {card.next_action_date && (
        <p className={`mt-2 flex items-center gap-1 ${deadlineClasses}`}>
          <CalendarClock className="h-3 w-3 shrink-0" />
          <span>
            {deadlinePrefix} {formatDateBRT(card.next_action_date)}
          </span>
        </p>
      )}

      {card.latest_email_subject && (
        <p
          title={card.latest_email_subject}
          className="mt-1.5 truncate text-[10px] text-slate-500"
        >
          Último e-mail: {card.latest_email_subject}
        </p>
      )}

      {card.latest_tailored_resume_id && (
        <div className="mt-2.5 flex items-center justify-between gap-1.5 border-t border-slate-100 pt-2">
          <span className="text-[10px] font-medium text-slate-500">
            CV ({card.tailored_resumes_count})
          </span>
          <div className="flex items-center gap-1">
            <a
              href={getTailoredDownloadUrl(card.latest_tailored_resume_id, "pdf")}
              target="_blank"
              rel="noreferrer noopener"
              onClick={(event) => event.stopPropagation()}
              className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] font-semibold text-slate-800 hover:bg-slate-100"
            >
              <Download className="h-2.5 w-2.5" />
              <span>PDF</span>
            </a>
            <a
              href={getTailoredDownloadUrl(card.latest_tailored_resume_id, "docx")}
              target="_blank"
              rel="noreferrer noopener"
              onClick={(event) => event.stopPropagation()}
              className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-2.5 w-2.5" />
              <span>DOCX</span>
            </a>
          </div>
        </div>
      )}
    </div>
  );
});
