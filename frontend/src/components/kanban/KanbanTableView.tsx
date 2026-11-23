import { useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  CalendarClock,
  Clock,
  Download,
  ExternalLink,
  Loader2,
  Target,
  UserCheck,
} from "lucide-react";
import { getTailoredDownloadUrl } from "../../services/tailor";
import type { ApplicationCardRead, ApplicationStatus } from "../../types/application";
import {
  APPLICATION_STATUS_LABELS,
  ORDERED_APPLICATION_STATUSES,
  getColumnForStatus,
  KANBAN_COLUMNS,
} from "../../utils/applicationStatus";
import { formatDateBRT, formatDateTimeBRT } from "../../utils/date";
import { isSafeHttpUrl } from "../../utils/url";
import { getDeadlineUrgency, getStalledDays } from "./KanbanKpiBar";

type SortKey =
  | "company"
  | "role"
  | "profile"
  | "status"
  | "score"
  | "deadline"
  | "updated";

type SortDirection = "asc" | "desc";

interface KanbanTableViewProps {
  cards: ApplicationCardRead[];
  updatingCardIds: ReadonlySet<string>;
  onOpenDetail: (applicationId: string) => void;
  onChangeStatus: (applicationId: string, nextStatus: ApplicationStatus) => void;
}

const STATUS_ORDER_MAP: Record<ApplicationStatus, number> = ORDERED_APPLICATION_STATUSES.reduce(
  (acc, status, idx) => {
    acc[status] = idx;
    return acc;
  },
  {} as Record<ApplicationStatus, number>,
);

const COLUMN_BADGE_MAP: Record<string, string> = KANBAN_COLUMNS.reduce(
  (acc, col) => {
    acc[col.id] = col.badgeClasses;
    return acc;
  },
  {} as Record<string, string>,
);

function compareNullableText(a: string | null | undefined, b: string | null | undefined, dir: SortDirection): number {
  const valA = (a ?? "").trim();
  const valB = (b ?? "").trim();
  if (!valA && !valB) {
    return 0;
  }
  if (!valA) {
    return 1;
  }
  if (!valB) {
    return -1;
  }
  const cmp = valA.localeCompare(valB, "pt-BR", { sensitivity: "base" });
  return dir === "asc" ? cmp : -cmp;
}

function compareNullableNumber(a: number | null | undefined, b: number | null | undefined, dir: SortDirection): number {
  const hasA = typeof a === "number" && !Number.isNaN(a);
  const hasB = typeof b === "number" && !Number.isNaN(b);
  if (!hasA && !hasB) {
    return 0;
  }
  if (!hasA) {
    return 1;
  }
  if (!hasB) {
    return -1;
  }
  const cmp = (a as number) - (b as number);
  return dir === "asc" ? cmp : -cmp;
}

function compareNullableIsoDate(
  a: string | null | undefined,
  b: string | null | undefined,
  dir: SortDirection,
): number {
  const msA = a ? new Date(a).getTime() : Number.NaN;
  const msB = b ? new Date(b).getTime() : Number.NaN;
  const hasA = !Number.isNaN(msA);
  const hasB = !Number.isNaN(msB);
  if (!hasA && !hasB) {
    return 0;
  }
  if (!hasA) {
    return 1;
  }
  if (!hasB) {
    return -1;
  }
  const cmp = msA - msB;
  return dir === "asc" ? cmp : -cmp;
}

export function KanbanTableView({
  cards,
  updatingCardIds,
  onOpenDetail,
  onChangeStatus,
}: KanbanTableViewProps) {
  const [sortKey, setSortKey] = useState<SortKey>("updated");
  const [sortDir, setSortDir] = useState<SortDirection>("desc");

  function handleSort(key: SortKey) {
    if (sortKey === key) {
      setSortDir((prev) => (prev === "asc" ? "desc" : "asc"));
      return;
    }
    setSortKey(key);
    setSortDir(key === "score" || key === "updated" ? "desc" : "asc");
  }

  const sortedCards = useMemo(() => {
    const copy = [...cards];
    copy.sort((a, b) => {
      switch (sortKey) {
        case "company":
          return compareNullableText(a.company_name, b.company_name, sortDir);
        case "role":
          return compareNullableText(a.role_title, b.role_title, sortDir);
        case "profile":
          return compareNullableText(a.master_profile_name, b.master_profile_name, sortDir);
        case "status": {
          const cmp = STATUS_ORDER_MAP[a.status] - STATUS_ORDER_MAP[b.status];
          return sortDir === "asc" ? cmp : -cmp;
        }
        case "score": {
          const scoreA = a.latest_ats_score_after ?? a.job_ats_score;
          const scoreB = b.latest_ats_score_after ?? b.job_ats_score;
          return compareNullableNumber(scoreA, scoreB, sortDir);
        }
        case "deadline":
          return compareNullableIsoDate(a.next_action_date, b.next_action_date, sortDir);
        case "updated":
          return compareNullableIsoDate(a.last_status_change_at, b.last_status_change_at, sortDir);
      }
    });
    return copy;
  }, [cards, sortKey, sortDir]);

  function renderSortButton(key: SortKey, label: string) {
    const isActive = sortKey === key;
    return (
      <button
        type="button"
        onClick={() => handleSort(key)}
        className="inline-flex items-center gap-1 font-semibold text-slate-700 hover:text-slate-900"
      >
        <span>{label}</span>
        {isActive ? (
          sortDir === "asc" ? (
            <ArrowUp className="h-3.5 w-3.5 text-slate-900" />
          ) : (
            <ArrowDown className="h-3.5 w-3.5 text-slate-900" />
          )
        ) : (
          <ArrowUpDown className="h-3.5 w-3.5 text-slate-400" />
        )}
      </button>
    );
  }

  function getAriaSort(key: SortKey): "ascending" | "descending" | "none" {
    if (sortKey !== key) {
      return "none";
    }
    return sortDir === "asc" ? "ascending" : "descending";
  }

  if (cards.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center text-sm text-slate-500">
        Nenhuma candidatura encontrada com os filtros selecionados.
      </div>
    );
  }

  return (
    <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
      <div className="overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-left text-xs">
          <thead className="bg-slate-50">
            <tr>
              <th scope="col" aria-sort={getAriaSort("company")} className="px-4 py-3">
                {renderSortButton("company", "Empresa")}
              </th>
              <th scope="col" aria-sort={getAriaSort("role")} className="px-4 py-3">
                {renderSortButton("role", "Cargo")}
              </th>
              <th scope="col" aria-sort={getAriaSort("profile")} className="px-4 py-3">
                {renderSortButton("profile", "Perfil")}
              </th>
              <th scope="col" aria-sort={getAriaSort("status")} className="px-4 py-3">
                {renderSortButton("status", "Etapa")}
              </th>
              <th scope="col" aria-sort={getAriaSort("score")} className="px-4 py-3">
                {renderSortButton("score", "Score ATS")}
              </th>
              <th scope="col" aria-sort={getAriaSort("deadline")} className="px-4 py-3">
                {renderSortButton("deadline", "Prazo")}
              </th>
              <th scope="col" aria-sort={getAriaSort("updated")} className="px-4 py-3">
                {renderSortButton("updated", "Última atualização")}
              </th>
              <th scope="col" className="px-4 py-3 text-right font-semibold text-slate-700">
                Ações / CV
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-slate-100 bg-white">
            {sortedCards.map((card) => {
              const displayScore = card.latest_ats_score_after ?? card.job_ats_score;
              const deadlineUrgency = getDeadlineUrgency(card.next_action_date, card.status);
              const stalledDays = getStalledDays(card.last_status_change_at, card.status);
              const isUpdating = updatingCardIds.has(card.id);
              const statusBadgeClasses =
                COLUMN_BADGE_MAP[getColumnForStatus(card.status)] ??
                "border-slate-200 bg-slate-100 text-slate-700";

              return (
                <tr key={card.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 align-top">
                    <button
                      type="button"
                      onClick={() => onOpenDetail(card.id)}
                      className="text-left font-semibold text-slate-900 hover:underline"
                    >
                      {card.company_name}
                    </button>
                    {card.platform && (
                      <p className="mt-0.5 text-[11px] text-slate-500">{card.platform}</p>
                    )}
                  </td>

                  <td className="max-w-xs px-4 py-3 align-top">
                    <button
                      type="button"
                      onClick={() => onOpenDetail(card.id)}
                      className="text-left font-medium text-slate-800 hover:underline"
                    >
                      {card.role_title}
                    </button>
                    {stalledDays !== null && (
                      <p className="mt-1 inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1.5 py-0.5 text-[10px] text-slate-600 tabular-nums">
                        <Clock className="h-2.5 w-2.5 text-slate-500" />
                        <span>Parado há {stalledDays}d</span>
                      </p>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top whitespace-nowrap">
                    {card.master_profile_name ? (
                      <span className="inline-flex items-center gap-1 rounded border border-indigo-200 bg-indigo-50/70 px-2 py-0.5 text-[11px] font-medium text-indigo-800">
                        <UserCheck className="h-3 w-3 shrink-0" />
                        <span>{card.master_profile_name}</span>
                      </span>
                    ) : (
                      <span className="text-[11px] text-slate-400">Não vinculado</span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top whitespace-nowrap">
                    <div className="flex items-center gap-1.5">
                      <select
                        aria-label={`Alterar etapa de ${card.role_title} na ${card.company_name}`}
                        disabled={isUpdating}
                        value={card.status}
                        onChange={(event) => {
                          const nextStatus = event.target.value as ApplicationStatus;
                          if (nextStatus !== card.status) {
                            onChangeStatus(card.id, nextStatus);
                          }
                        }}
                        className={`rounded-lg border px-2 py-1 text-[11px] font-medium focus:border-slate-500 focus:outline-none disabled:opacity-60 ${statusBadgeClasses}`}
                      >
                        {ORDERED_APPLICATION_STATUSES.map((st) => (
                          <option key={st} value={st} className="bg-white text-slate-900">
                            {APPLICATION_STATUS_LABELS[st]}
                          </option>
                        ))}
                      </select>
                      {isUpdating && (
                        <Loader2 className="h-3.5 w-3.5 animate-spin text-slate-500" />
                      )}
                    </div>
                  </td>

                  <td className="px-4 py-3 align-top whitespace-nowrap">
                    {displayScore !== null && displayScore !== undefined ? (
                      <span className="inline-flex items-center gap-1 rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800 tabular-nums">
                        <Target className="h-3 w-3" />
                        <span>{displayScore}%</span>
                      </span>
                    ) : (
                      <span className="text-[11px] text-slate-400">—</span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top whitespace-nowrap">
                    {card.next_action_date ? (
                      <span
                        className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium ${
                          deadlineUrgency === "overdue"
                            ? "border border-rose-200 bg-rose-50 text-rose-800"
                            : deadlineUrgency === "soon"
                              ? "border border-amber-200 bg-amber-50 text-amber-800"
                              : "text-slate-700"
                        }`}
                      >
                        <CalendarClock className="h-3 w-3 shrink-0" />
                        <span>
                          {deadlineUrgency === "overdue" ? "Vencido: " : ""}
                          {formatDateBRT(card.next_action_date)}
                        </span>
                      </span>
                    ) : (
                      <span className="text-[11px] text-slate-400">Sem prazo</span>
                    )}
                  </td>

                  <td className="px-4 py-3 align-top whitespace-nowrap text-[11px] text-slate-600 tabular-nums">
                    {formatDateTimeBRT(card.last_status_change_at)}
                  </td>

                  <td className="px-4 py-3 text-right align-top whitespace-nowrap">
                    <div className="inline-flex items-center justify-end gap-1.5">
                      {card.latest_tailored_resume_id && (
                        <>
                          <a
                            href={getTailoredDownloadUrl(card.latest_tailored_resume_id, "pdf")}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-semibold text-slate-800 hover:bg-slate-100"
                          >
                            <Download className="h-3 w-3" />
                            <span>PDF</span>
                          </a>
                          <a
                            href={getTailoredDownloadUrl(card.latest_tailored_resume_id, "docx")}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1 rounded border border-slate-200 bg-white px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            <Download className="h-3 w-3" />
                            <span>DOCX</span>
                          </a>
                        </>
                      )}
                      {isSafeHttpUrl(card.job_url) && card.job_url && (
                        <a
                          href={card.job_url}
                          target="_blank"
                          rel="noreferrer noopener"
                          aria-label={`Abrir link externo da vaga ${card.role_title}`}
                          className="inline-flex items-center rounded border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-50 hover:text-slate-900"
                        >
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                      <button
                        type="button"
                        onClick={() => onOpenDetail(card.id)}
                        className="rounded border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-800 hover:bg-slate-100"
                      >
                        Detalhes
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
