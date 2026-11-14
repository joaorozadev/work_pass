/**
 * Utilitarios centralizados para conversao de datas UTC para o fuso horario de Brasilia (BRT / UTC-3).
 */

const BRT_TIMEZONE = "America/Sao_Paulo";

export function formatDateTimeBRT(isoUtcDate: string | null | undefined): string {
  if (!isoUtcDate) {
    return "Não informado";
  }

  const parsed = new Date(isoUtcDate);
  if (Number.isNaN(parsed.getTime())) {
    return "Data inválida";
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
    return "Não informado";
  }

  const parsed = new Date(isoUtcDate);
  if (Number.isNaN(parsed.getTime())) {
    return "Data inválida";
  }

  return new Intl.DateTimeFormat("pt-BR", {
    timeZone: BRT_TIMEZONE,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(parsed);
}

export function toDateTimeLocalBRT(isoUtcDate: string | null | undefined): string {
  if (!isoUtcDate) {
    return "";
  }
  const parsed = new Date(isoUtcDate);
  if (Number.isNaN(parsed.getTime())) {
    return "";
  }
  const formatted = new Intl.DateTimeFormat("sv-SE", {
    timeZone: BRT_TIMEZONE,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  }).format(parsed);
  return formatted.replace(" ", "T");
}

export function fromDateTimeLocalBRT(localValue: string): string | null {
  const clean = localValue.trim();
  if (!clean) {
    return null;
  }
  const parsed = new Date(`${clean}:00-03:00`);
  if (Number.isNaN(parsed.getTime())) {
    return null;
  }
  return parsed.toISOString();
}
