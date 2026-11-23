import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  Briefcase,
  CalendarClock,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Circle,
  Compass,
  FileText,
  KeyRound,
  Loader2,
  Mail,
  Radar,
  RefreshCw,
  Sparkles,
  Target,
  TrendingUp,
  UserCheck,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { isAbortError } from "../services/api";
import { getDashboardSummary } from "../services/dashboard";
import type { DashboardSummaryResponse } from "../types/dashboard";
import { JOB_SOURCE_LABELS, WORK_MODEL_LABELS } from "../types/jobPosting";
import { getStatusLabel } from "../utils/applicationStatus";
import { formatDateTimeBRT } from "../utils/date";

const CHECKLIST_COLLAPSED_KEY = "workpass:dashboard:checklist-collapsed";

type DashboardDestination = "master-profile" | "radar" | "studio" | "kanban" | "settings";

export interface DashboardPageProps {
  onNavigate: (section: DashboardDestination) => void;
  onOpenStudioJob: (jobId: string) => void;
  onOpenKanbanApplication: (applicationId: string) => void;
}

function readCollapsedPreference(): boolean {
  try {
    return window.localStorage.getItem(CHECKLIST_COLLAPSED_KEY) === "true";
  } catch {
    return false;
  }
}

function saveCollapsedPreference(collapsed: boolean): void {
  try {
    window.localStorage.setItem(CHECKLIST_COLLAPSED_KEY, collapsed ? "true" : "false");
  } catch {
    // Ignora caso armazenamento local esteja indisponivel
  }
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

export function DashboardPage({
  onNavigate,
  onOpenStudioJob,
  onOpenKanbanApplication,
}: DashboardPageProps) {
  const [summary, setSummary] = useState<DashboardSummaryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isChecklistCollapsed, setIsChecklistCollapsed] = useState<boolean>(() =>
    readCollapsedPreference(),
  );
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const isMountedRef = useRef(true);
  const abortRef = useRef<AbortController | null>(null);
  const requestSeqRef = useRef(0);

  const loadSummary = useCallback(async (isManualRefresh = false) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const seq = ++requestSeqRef.current;

    if (isManualRefresh) {
      setIsRefreshing(true);
    } else {
      setIsLoading(true);
    }
    setFeedback(null);

    try {
      const data = await getDashboardSummary(controller.signal);
      if (!isMountedRef.current || seq !== requestSeqRef.current) {
        return;
      }
      setSummary(data);
    } catch (err: unknown) {
      if (isAbortError(err) || !isMountedRef.current || seq !== requestSeqRef.current) {
        return;
      }
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Não foi possível carregar o resumo da Visão Geral.",
      });
    } finally {
      if (isMountedRef.current && seq === requestSeqRef.current) {
        setIsLoading(false);
        setIsRefreshing(false);
      }
    }
  }, []);

  useEffect(() => {
    isMountedRef.current = true;
    void loadSummary(false);
    return () => {
      isMountedRef.current = false;
      abortRef.current?.abort();
    };
  }, [loadSummary]);

  function toggleChecklist() {
    setIsChecklistCollapsed((prev) => {
      const next = !prev;
      saveCollapsedPreference(next);
      return next;
    });
  }

  if (isLoading && !summary) {
    return (
      <div className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
        <Loader2 className="h-5 w-5 animate-spin text-slate-700" />
        <span>Carregando sua Visão Geral...</span>
      </div>
    );
  }

  const onboarding = summary?.onboarding ?? {
    has_master_profile: false,
    has_ai_provider_configured: false,
    has_collected_jobs: false,
    has_tailored_resume: false,
    has_kanban_application: false,
    has_imap_configured: false,
    completed_steps: 0,
    total_steps: 5,
  };

  const funnel = summary?.funnel ?? {
    total_applications: 0,
    active_applications: 0,
    interviews_count: 0,
    offers_count: 0,
    response_rate_pct: 0,
    upcoming_deadlines_count: 0,
    overdue_deadlines_count: 0,
  };

  const progressPct = Math.min(
    100,
    Math.round((onboarding.completed_steps / Math.max(1, onboarding.total_steps)) * 100),
  );

  const essentialSteps: Array<{
    id: string;
    done: boolean;
    title: string;
    why: string;
    ctaLabel: string;
    doneCtaLabel: string;
    target: DashboardDestination;
    icon: typeof UserCheck;
  }> = [
    {
      id: "profile",
      done: onboarding.has_master_profile,
      title: "1. Cadastrar seu primeiro Perfil de Currículo",
      why: "Serve como base oficial e verdadeira da sua carreira. A IA nunca inventa experiências fora dele.",
      ctaLabel: "Criar meu perfil",
      doneCtaLabel: "Gerenciar perfis",
      target: "master-profile",
      icon: UserCheck,
    },
    {
      id: "ai",
      done: onboarding.has_ai_provider_configured,
      title: "2. Configurar chave gratuita de IA (Gemini ou Groq)",
      why: "Habilita a adaptação de currículos e o preparador de entrevistas com custo zero.",
      ctaLabel: "Configurar chave gratuita de IA",
      doneCtaLabel: "Ver provedores",
      target: "settings",
      icon: KeyRound,
    },
    {
      id: "jobs",
      done: onboarding.has_collected_jobs,
      title: "3. Buscar ou capturar suas primeiras vagas",
      why: "Reúne vagas dos portais do Brasil e calcula sua compatibilidade sem gastar cota de IA.",
      ctaLabel: "Buscar primeiras vagas",
      doneCtaLabel: "Abrir Radar",
      target: "radar",
      icon: Radar,
    },
    {
      id: "tailor",
      done: onboarding.has_tailored_resume,
      title: "4. Adaptar seu primeiro currículo para uma vaga",
      why: "Destaca suas conquistas reais mais alinhadas à vaga e gera arquivos PDF e Word prontos para envio.",
      ctaLabel: "Adaptar primeiro currículo",
      doneCtaLabel: "Abrir Estúdio",
      target: "studio",
      icon: FileText,
    },
    {
      id: "kanban",
      done: onboarding.has_kanban_application,
      title: "5. Acompanhar uma candidatura em Minhas Candidaturas",
      why: "Centraliza etapas, prazos, anotações e preparação de entrevistas em um só painel.",
      ctaLabel: "Abrir minhas candidaturas",
      doneCtaLabel: "Ver candidaturas",
      target: "kanban",
      icon: Briefcase,
    },
  ];

  const responseRateFormatted = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 1,
  }).format(funnel.response_rate_pct);

  return (
    <div className="space-y-6">
      <FeedbackBanner feedback={feedback} />

      {/* Bloco 1: Checklist Interativo Primeiros Passos */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
                <Compass className="h-4 w-4" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-base font-semibold text-slate-900">Primeiros Passos</h2>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      onboarding.completed_steps >= onboarding.total_steps
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-slate-100 text-slate-700"
                    }`}
                  >
                    {onboarding.completed_steps} de {onboarding.total_steps} passos essenciais
                  </span>
                  {onboarding.has_imap_configured && (
                    <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800">
                      E-mail automático ativo
                    </span>
                  )}
                </div>
                <p className="mt-0.5 text-xs text-slate-500">
                  {summary && summary.profiles_count > 0
                    ? `${summary.profiles_count} perfil(is) cadastrado(s) • ${summary.active_ai_providers_count} provedor(es) de IA pronto(s)`
                    : "Siga a sequência abaixo para deixar o WorkPass pronto para uso em poucos minutos."}
                </p>
              </div>
            </div>

            <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-slate-100">
              <div
                className={`h-full rounded-full transition-all ${
                  onboarding.completed_steps >= onboarding.total_steps
                    ? "bg-emerald-600"
                    : "bg-slate-900"
                }`}
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={isRefreshing}
              onClick={() => void loadSummary(true)}
              aria-label="Atualizar resumo da Visão Geral"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${isRefreshing ? "animate-spin" : ""}`} />
              <span>Atualizar</span>
            </button>

            <button
              type="button"
              aria-expanded={!isChecklistCollapsed}
              onClick={toggleChecklist}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              {isChecklistCollapsed ? (
                <>
                  <ChevronDown className="h-3.5 w-3.5" />
                  <span>Mostrar passos</span>
                </>
              ) : (
                <>
                  <ChevronUp className="h-3.5 w-3.5" />
                  <span>Recolher</span>
                </>
              )}
            </button>
          </div>
        </div>

        {!isChecklistCollapsed && (
          <div className="mt-5 space-y-2.5 border-t border-slate-100 pt-4">
            {essentialSteps.map((step) => {
              const Icon = step.icon;
              return (
                <div
                  key={step.id}
                  className={`flex flex-col gap-3 rounded-xl border p-3.5 sm:flex-row sm:items-center sm:justify-between ${
                    step.done
                      ? "border-emerald-200 bg-emerald-50/40"
                      : "border-slate-200 bg-slate-50/60"
                  }`}
                >
                  <div className="flex items-start gap-3">
                    {step.done ? (
                      <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                    ) : (
                      <Circle className="mt-0.5 h-5 w-5 shrink-0 text-slate-400" />
                    )}
                    <div>
                      <p className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                        <Icon className="h-3.5 w-3.5 text-slate-500" />
                        <span>{step.title}</span>
                      </p>
                      <p className="mt-0.5 text-xs text-slate-600">{step.why}</p>
                    </div>
                  </div>

                  <button
                    type="button"
                    onClick={() => onNavigate(step.target)}
                    className={`inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg px-3.5 py-2 text-xs font-semibold transition ${
                      step.done
                        ? "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                        : "bg-slate-900 text-white hover:bg-slate-800"
                    }`}
                  >
                    <span>{step.done ? step.doneCtaLabel : step.ctaLabel}</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}

            {/* Passo opcional: E-mail Automático */}
            <div
              className={`flex flex-col gap-3 rounded-xl border border-dashed p-3.5 sm:flex-row sm:items-center sm:justify-between ${
                onboarding.has_imap_configured
                  ? "border-emerald-200 bg-emerald-50/40"
                  : "border-slate-300 bg-white"
              }`}
            >
              <div className="flex items-start gap-3">
                {onboarding.has_imap_configured ? (
                  <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                ) : (
                  <Mail className="mt-0.5 h-5 w-5 shrink-0 text-slate-400" />
                )}
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-slate-900">
                      E-mail Automático: acompanhar respostas na caixa de entrada
                    </p>
                    <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                      Opcional
                    </span>
                  </div>
                  <p className="mt-0.5 text-xs text-slate-600">
                    Conecta em modo estritamente somente leitura para identificar convites e
                    retornos de processos seletivos sem alterar seus e-mails.
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => onNavigate("settings")}
                className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <span>
                  {onboarding.has_imap_configured
                    ? "Gerenciar e-mail"
                    : "Conectar e-mail (Opcional)"}
                </span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Bloco 2: 4 Cards KPI do Funil */}
      <section aria-label="Indicadores do funil de candidaturas" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Candidaturas Ativas</span>
            <Briefcase className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {funnel.active_applications}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            {funnel.total_applications} registrada(s) no total • {funnel.offers_count} proposta(s)
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Entrevistas e Testes</span>
            <Sparkles className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {funnel.interviews_count}
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Processos atualmente em etapa técnica ou entrevista
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Taxa de Avanço</span>
            <TrendingUp className="h-4 w-4 text-slate-400" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {responseRateFormatted}%
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Retornos recebidos sobre candidaturas já enviadas
          </p>
        </div>

        <div
          className={`rounded-xl border p-4 shadow-xs ${
            funnel.overdue_deadlines_count > 0
              ? "border-rose-200 bg-rose-50/40"
              : "border-slate-200 bg-white"
          }`}
        >
          <div className="flex items-center justify-between text-xs font-medium text-slate-600">
            <span>Prazos e Ações</span>
            <CalendarClock
              className={`h-4 w-4 ${
                funnel.overdue_deadlines_count > 0 ? "text-rose-600" : "text-slate-400"
              }`}
            />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900 tabular-nums">
            {funnel.upcoming_deadlines_count + funnel.overdue_deadlines_count}
          </p>
          <p
            className={`mt-1 text-xs ${
              funnel.overdue_deadlines_count > 0 ? "font-medium text-rose-700" : "text-slate-500"
            }`}
          >
            {funnel.overdue_deadlines_count} atrasado(s) • {funnel.upcoming_deadlines_count} nos
            próximos 7 dias
          </p>
        </div>
      </section>

      {/* Bloco 3: Grid 2 Colunas (Prazos + Melhores Vagas) */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Esquerda: Próximos Prazos e Entrevistas */}
        <section className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <CalendarClock className="h-4 w-4 text-slate-700" />
                <span>Próximos Prazos e Entrevistas</span>
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Clique em um compromisso para abrir o cartão correspondente no Kanban.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("kanban")}
              className="shrink-0 text-xs font-semibold text-slate-700 hover:text-slate-900 hover:underline"
            >
              Ver todos
            </button>
          </div>

          {!summary || summary.upcoming_deadlines.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
              <CalendarClock className="h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-800">
                Nenhum prazo agendado no momento
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Defina datas de próxima ação ou entrevistas dentro de cada candidatura.
              </p>
              <button
                type="button"
                onClick={() => onNavigate("kanban")}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <span>Abrir Minhas Candidaturas</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <div className="space-y-2.5">
              {summary.upcoming_deadlines.map((item) => (
                <button
                  key={item.application_id}
                  type="button"
                  onClick={() => onOpenKanbanApplication(item.application_id)}
                  className={`flex w-full items-start justify-between gap-3 rounded-xl border p-3.5 text-left transition ${
                    item.is_overdue
                      ? "border-rose-200 bg-rose-50/60 hover:border-rose-300 hover:bg-rose-50"
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-sm font-semibold text-slate-900">
                        {item.role_title}
                      </span>
                      {item.is_overdue && (
                        <span className="inline-flex items-center gap-1 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-rose-800">
                          <AlertTriangle className="h-3 w-3" />
                          <span>Atrasado</span>
                        </span>
                      )}
                    </div>
                    <p className="mt-0.5 truncate text-xs text-slate-600">
                      {item.company_name} • {getStatusLabel(item.status)}
                      {item.master_profile_name ? ` • Perfil: ${item.master_profile_name}` : ""}
                    </p>
                    <p
                      className={`mt-1.5 text-xs font-medium ${
                        item.is_overdue ? "text-rose-700" : "text-slate-700"
                      }`}
                    >
                      Prazo: {formatDateTimeBRT(item.next_action_date)}
                    </p>
                  </div>

                  <span className="mt-1 inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-slate-700">
                    <span>Abrir</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </span>
                </button>
              ))}
            </div>
          )}
        </section>

        {/* Direita: Melhores Vagas do Radar */}
        <section className="flex flex-col rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="mb-4 flex items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
                <Target className="h-4 w-4 text-slate-700" />
                <span>Melhores Vagas do Radar</span>
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Oportunidades recentes com maior compatibilidade calculada para seu perfil.
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate("radar")}
              className="shrink-0 text-xs font-semibold text-slate-700 hover:text-slate-900 hover:underline"
            >
              Abrir Radar
            </button>
          </div>

          {!summary || summary.top_jobs.length === 0 ? (
            <div className="flex flex-1 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-8 text-center">
              <Radar className="h-7 w-7 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-800">
                Nenhuma vaga coletada ainda
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Busque vagas nos portais brasileiros ou capture um link manualmente.
              </p>
              <button
                type="button"
                onClick={() => onNavigate("radar")}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
              >
                <span>Ir para o Radar de Vagas</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </button>
            </div>
          ) : (
            <div className="space-y-2.5">
              {summary.top_jobs.map((job) => (
                <div
                  key={job.id}
                  className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-3.5 transition hover:border-slate-300 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[10px] font-semibold text-white">
                        {JOB_SOURCE_LABELS[job.source]}
                      </span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-700">
                        {WORK_MODEL_LABELS[job.work_model]}
                      </span>
                      {job.is_saved_application && (
                        <span className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-medium text-emerald-700">
                          Salva no Kanban
                        </span>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => onOpenStudioJob(job.id)}
                      className="mt-1.5 block truncate text-left text-sm font-semibold text-slate-900 hover:underline"
                    >
                      {job.title}
                    </button>
                    <p className="mt-0.5 truncate text-xs text-slate-600">
                      {job.company_name}
                      {job.location ? ` • ${job.location}` : ""}
                    </p>
                  </div>

                  <div className="flex shrink-0 items-center gap-2">
                    <span
                      className={`rounded-lg border px-2.5 py-1 text-xs font-bold tabular-nums ${getScoreBadgeClasses(
                        job.ats_score,
                      )}`}
                    >
                      {job.ats_score}%
                    </span>
                    <button
                      type="button"
                      onClick={() => onOpenStudioJob(job.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-100"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Adaptar CV</span>
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
