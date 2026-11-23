import { useMemo } from "react";
import { Briefcase, CalendarClock, TrendingUp, Users } from "lucide-react";
import type { ApplicationCardRead, ApplicationStatus } from "../../types/application";

export type DeadlineUrgency = "none" | "overdue" | "soon" | "future" | "closed";

const CLOSED_STATUSES: ReadonlySet<ApplicationStatus> = new Set(["REJECTED", "WITHDRAWN"]);
const INTERVIEW_STATUSES: ReadonlySet<ApplicationStatus> = new Set([
  "TECHNICAL_TEST",
  "INTERVIEW",
]);
const ADVANCED_STATUSES: ReadonlySet<ApplicationStatus> = new Set([
  "SCREENING",
  "TECHNICAL_TEST",
  "INTERVIEW",
  "OFFER",
]);
const SENT_PLUS_STATUSES: ReadonlySet<ApplicationStatus> = new Set([
  "APPLIED",
  "SCREENING",
  "TECHNICAL_TEST",
  "INTERVIEW",
  "OFFER",
  "REJECTED",
  "WITHDRAWN",
]);
const ACTIVE_WAITING_STATUSES: ReadonlySet<ApplicationStatus> = new Set([
  "APPLIED",
  "SCREENING",
  "TECHNICAL_TEST",
  "INTERVIEW",
]);

const SEVENTY_TWO_HOURS_MS = 72 * 60 * 60 * 1000;
const ONE_DAY_MS = 24 * 60 * 60 * 1000;

export function isClosedApplicationStatus(status: ApplicationStatus): boolean {
  return CLOSED_STATUSES.has(status);
}

export function getDeadlineUrgency(
  nextActionDate: string | null | undefined,
  status: ApplicationStatus,
  nowMs = Date.now(),
): DeadlineUrgency {
  if (!nextActionDate) {
    return "none";
  }
  const deadlineMs = new Date(nextActionDate).getTime();
  if (Number.isNaN(deadlineMs)) {
    return "none";
  }
  if (isClosedApplicationStatus(status)) {
    return "closed";
  }
  const diffMs = deadlineMs - nowMs;
  if (diffMs < 0) {
    return "overdue";
  }
  if (diffMs <= SEVENTY_TWO_HOURS_MS) {
    return "soon";
  }
  return "future";
}

export function getStalledDays(
  lastStatusChangeAt: string | null | undefined,
  status: ApplicationStatus,
  nowMs = Date.now(),
): number | null {
  if (!lastStatusChangeAt || !ACTIVE_WAITING_STATUSES.has(status)) {
    return null;
  }
  const changedMs = new Date(lastStatusChangeAt).getTime();
  if (Number.isNaN(changedMs)) {
    return null;
  }
  const diffDays = Math.floor((nowMs - changedMs) / ONE_DAY_MS);
  return diffDays > 7 ? diffDays : null;
}

interface KanbanKpiBarProps {
  cards: ApplicationCardRead[];
  isDeadlineFilterActive: boolean;
  onToggleDeadlineFilter: () => void;
}

export function KanbanKpiBar({
  cards,
  isDeadlineFilterActive,
  onToggleDeadlineFilter,
}: KanbanKpiBarProps) {
  const metrics = useMemo(() => {
    const nowMs = Date.now();
    let activeCount = 0;
    let interviewCount = 0;
    let advancedCount = 0;
    let sentPlusCount = 0;
    let overdueCount = 0;
    let dueSoonCount = 0;

    for (const card of cards) {
      if (!isClosedApplicationStatus(card.status)) {
        activeCount += 1;
      }
      if (INTERVIEW_STATUSES.has(card.status)) {
        interviewCount += 1;
      }
      if (ADVANCED_STATUSES.has(card.status)) {
        advancedCount += 1;
      }
      if (SENT_PLUS_STATUSES.has(card.status)) {
        sentPlusCount += 1;
      }
      const urgency = getDeadlineUrgency(card.next_action_date, card.status, nowMs);
      if (urgency === "overdue") {
        overdueCount += 1;
      } else if (urgency === "soon") {
        dueSoonCount += 1;
      }
    }

    const advancementRate =
      sentPlusCount > 0 ? Math.round((advancedCount / sentPlusCount) * 1000) / 10 : 0;

    return {
      activeCount,
      interviewCount,
      advancedCount,
      sentPlusCount,
      advancementRate,
      overdueCount,
      dueSoonCount,
      urgentCount: overdueCount + dueSoonCount,
    };
  }, [cards]);

  const formattedRate = `${metrics.advancementRate
    .toFixed(metrics.advancementRate % 1 === 0 ? 0 : 1)
    .replace(".", ",")}%`;

  const urgentSubtitle = (() => {
    if (isDeadlineFilterActive) {
      return "Filtro 'Com prazo' ativo (clique para limpar)";
    }
    if (metrics.overdueCount > 0 && metrics.dueSoonCount > 0) {
      return `${metrics.overdueCount} atrasado(s) e ${metrics.dueSoonCount} em até 72h`;
    }
    if (metrics.overdueCount > 0) {
      return `${metrics.overdueCount} prazo(s) atrasado(s) — clique para filtrar`;
    }
    if (metrics.dueSoonCount > 0) {
      return `${metrics.dueSoonCount} nas próximas 72h — clique para filtrar`;
    }
    return "Clique para filtrar 'Com prazo'";
  })();

  const urgentButtonClasses = isDeadlineFilterActive
    ? "border-amber-400 bg-amber-50/80 ring-1 ring-amber-300"
    : metrics.overdueCount > 0
      ? "border-rose-200 bg-rose-50/40 hover:border-rose-300 hover:bg-rose-50/70"
      : metrics.dueSoonCount > 0
        ? "border-amber-200 bg-amber-50/40 hover:border-amber-300 hover:bg-amber-50/70"
        : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50";

  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium text-slate-500">Ativas no Funil</span>
          <Briefcase className="h-4 w-4 text-slate-400" />
        </div>
        <p className="mt-1 text-xl font-bold text-slate-900 tabular-nums">
          {metrics.activeCount}
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">
          {cards.length} candidatura(s) listada(s)
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium text-slate-500">
            Em Entrevista / Teste
          </span>
          <Users className="h-4 w-4 text-violet-500" />
        </div>
        <p className="mt-1 text-xl font-bold text-slate-900 tabular-nums">
          {metrics.interviewCount}
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">
          Testes técnicos e entrevistas
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium text-slate-500">Taxa de Avanço</span>
          <TrendingUp className="h-4 w-4 text-emerald-600" />
        </div>
        <p className="mt-1 text-xl font-bold text-slate-900 tabular-nums">
          {formattedRate}
        </p>
        <p className="mt-0.5 text-[11px] text-slate-500">
          {metrics.sentPlusCount > 0
            ? `${metrics.advancedCount} de ${metrics.sentPlusCount} enviada(s)`
            : "Aguardando candidaturas enviadas"}
        </p>
      </div>

      <button
        type="button"
        onClick={onToggleDeadlineFilter}
        aria-pressed={isDeadlineFilterActive}
        className={`rounded-xl border px-4 py-3 text-left shadow-xs transition ${urgentButtonClasses}`}
      >
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium text-slate-600">Prazos Urgentes</span>
          <CalendarClock
            className={`h-4 w-4 ${
              metrics.overdueCount > 0
                ? "text-rose-600"
                : metrics.dueSoonCount > 0
                  ? "text-amber-600"
                  : "text-slate-400"
            }`}
          />
        </div>
        <p
          className={`mt-1 text-xl font-bold tabular-nums ${
            metrics.overdueCount > 0
              ? "text-rose-700"
              : metrics.dueSoonCount > 0
                ? "text-amber-800"
                : "text-slate-900"
          }`}
        >
          {metrics.urgentCount}
        </p>
        <p className="mt-0.5 truncate text-[11px] text-slate-600">{urgentSubtitle}</p>
      </button>
    </div>
  );
}
