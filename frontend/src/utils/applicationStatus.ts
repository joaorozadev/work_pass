import type { ApplicationStatus } from "../types/application";

export type KanbanColumnId =
  | "SAVED"
  | "TAILORING"
  | "APPLIED"
  | "SCREENING"
  | "TECHNICAL_TEST"
  | "INTERVIEW"
  | "OFFER"
  | "REJECTED";

export interface KanbanColumnConfig {
  id: KanbanColumnId;
  label: string;
  headerClasses: string;
  badgeClasses: string;
}

export const KANBAN_COLUMNS: KanbanColumnConfig[] = [
  {
    id: "SAVED",
    label: "Salvas",
    headerClasses: "border-slate-200 bg-slate-100 text-slate-800",
    badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
  },
  {
    id: "TAILORING",
    label: "Adaptando CV",
    headerClasses: "border-indigo-200 bg-indigo-50 text-indigo-900",
    badgeClasses: "border-indigo-200 bg-indigo-50 text-indigo-800",
  },
  {
    id: "APPLIED",
    label: "Candidatura Enviada",
    headerClasses: "border-sky-200 bg-sky-50 text-sky-900",
    badgeClasses: "border-sky-200 bg-sky-50 text-sky-800",
  },
  {
    id: "SCREENING",
    label: "Triagem / RH",
    headerClasses: "border-cyan-200 bg-cyan-50 text-cyan-900",
    badgeClasses: "border-cyan-200 bg-cyan-50 text-cyan-800",
  },
  {
    id: "TECHNICAL_TEST",
    label: "Teste Técnico",
    headerClasses: "border-amber-200 bg-amber-50 text-amber-900",
    badgeClasses: "border-amber-200 bg-amber-50 text-amber-800",
  },
  {
    id: "INTERVIEW",
    label: "Entrevista",
    headerClasses: "border-violet-200 bg-violet-50 text-violet-900",
    badgeClasses: "border-violet-200 bg-violet-50 text-violet-800",
  },
  {
    id: "OFFER",
    label: "Proposta",
    headerClasses: "border-emerald-200 bg-emerald-50 text-emerald-900",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
  },
  {
    id: "REJECTED",
    label: "Rejeitada / Encerrada",
    headerClasses: "border-rose-200 bg-rose-50 text-rose-900",
    badgeClasses: "border-rose-200 bg-rose-50 text-rose-800",
  },
];

export const ORDERED_APPLICATION_STATUSES: ApplicationStatus[] = [
  "SAVED",
  "TAILORING",
  "APPLIED",
  "SCREENING",
  "TECHNICAL_TEST",
  "INTERVIEW",
  "OFFER",
  "REJECTED",
  "WITHDRAWN",
];

export const APPLICATION_STATUS_LABELS: Record<ApplicationStatus, string> = {
  SAVED: "Salvas",
  TAILORING: "Adaptando CV",
  APPLIED: "Candidatura Enviada",
  SCREENING: "Triagem / RH",
  TECHNICAL_TEST: "Teste Técnico",
  INTERVIEW: "Entrevista",
  OFFER: "Proposta",
  REJECTED: "Rejeitada",
  WITHDRAWN: "Encerrada / Desistida",
};

export function getColumnForStatus(status: ApplicationStatus): KanbanColumnId {
  return status === "WITHDRAWN" ? "REJECTED" : status;
}

export function getStatusLabel(status: ApplicationStatus): string {
  return APPLICATION_STATUS_LABELS[status] ?? status;
}
