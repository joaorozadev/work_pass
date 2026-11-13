/**
 * Utilitarios centralizados para conversao de datas UTC para o fuso horario de Brasilia (BRT / UTC-3).
 */

const BRT_TIMEZONE = "America/Sao_Paulo";

export function formatDateTimeBRT(isoUtcDate: string | null | undefined): string {
  if (!isoUtcDate) {
    return "Nao informado";
  }

  const parsed = new Date(isoUtcDate);
  if (Number.isNaN(parsed.getTime())) {
    return "Data invalida";
  }

  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: BRT_TIMEZONE,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}

export function formatDateBRT(isoUtcDate: string | null | undefined): string {
  if (!isoUtcDate) {
    return "Nao informado";
  }

  const parsed = new Date(isoUtcDate);
  if (Number.isNaN(parsed.getTime())) {
    return "Data invalida";
  }

  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: BRT_TIMEZONE,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(parsed);
}
