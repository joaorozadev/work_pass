import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Cpu,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Mail,
  MailCheck,
  RefreshCw,
  Save,
  Search,
  Server,
  ShieldCheck,
  Trash2,
  Wifi,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { isAbortError } from "../services/api";
import {
  getImapStatus,
  listEmailEvents,
  syncImapEmailsNow,
  testImapConnection,
} from "../services/emails";
import { getAppSettings, updateAppSettings } from "../services/settings";
import { getLlmProvidersStatus } from "../services/tailor";
import type {
  EmailEventListItem,
  EmailSyncReport,
  EmailTestConnectionResponse,
  ImapSyncStatusResponse,
} from "../types/emailTracking";
import type { AppSettingsRead, AppSettingsUpdate } from "../types/settings";
import type { LLMProvidersStatusResponse } from "../types/tailoredResume";
import { getStatusLabel } from "../utils/applicationStatus";
import { formatDateTimeBRT } from "../utils/date";

function parseLinesList(raw: string): string[] {
  return raw
    .split(/[\n,]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

const PROVIDER_NAMES: Record<string, string> = {
  gemini: "Google Gemini Free Tier",
  groq: "Groq Free Tier",
  ollama: "Ollama Local",
};

const IMAP_PRESETS = [
  {
    id: "gmail",
    label: "Gmail",
    host: "imap.gmail.com",
    port: 993,
    hint: "Requer Verificação em 2 Etapas + Senha de App na Conta Google.",
  },
  {
    id: "outlook",
    label: "Outlook / Hotmail",
    host: "outlook.office365.com",
    port: 993,
    hint: "Use Senha de App da conta Microsoft com IMAP habilitado.",
  },
  {
    id: "icloud",
    label: "iCloud Mail",
    host: "imap.mail.me.com",
    port: 993,
    hint: "Gere uma senha específica de app em appleid.apple.com.",
  },
] as const;

export function SettingsPage() {
  const [settings, setSettings] = useState<AppSettingsRead | null>(null);
  const [providersStatus, setProvidersStatus] = useState<LLMProvidersStatusResponse | null>(null);
  const [imapStatus, setImapStatus] = useState<ImapSyncStatusResponse | null>(null);
  const [emailEvents, setEmailEvents] = useState<EmailEventListItem[]>([]);

  // Campos de IA
  const [geminiKeyInput, setGeminiKeyInput] = useState("");
  const [showGeminiKey, setShowGeminiKey] = useState(false);
  const [clearGeminiKey, setClearGeminiKey] = useState(false);
  const [geminiModel, setGeminiModel] = useState("gemini-2.5-flash");

  const [groqKeyInput, setGroqKeyInput] = useState("");
  const [showGroqKey, setShowGroqKey] = useState(false);
  const [clearGroqKey, setClearGroqKey] = useState(false);
  const [groqModel, setGroqModel] = useState("llama-3.3-70b-versatile");

  const [ollamaBaseUrl, setOllamaBaseUrl] = useState("http://localhost:11434");
  const [ollamaModel, setOllamaModel] = useState("qwen2.5:7b");

  // Campos IMAP
  const [imapEnabled, setImapEnabled] = useState(false);
  const [imapHost, setImapHost] = useState("imap.gmail.com");
  const [imapPort, setImapPort] = useState("993");
  const [imapUser, setImapUser] = useState("");
  const [imapPasswordInput, setImapPasswordInput] = useState("");
  const [showImapPassword, setShowImapPassword] = useState(false);
  const [clearImapPassword, setClearImapPassword] = useState(false);
  const [imapSyncIntervalMinutes, setImapSyncIntervalMinutes] = useState("30");
  const [imapLookbackDays, setImapLookbackDays] = useState("30");
  const [activePresetHint, setActivePresetHint] = useState<string | null>(null);

  // Campos Coleta de Vagas
  const [schedulerEnabled, setSchedulerEnabled] = useState(true);
  const [scrapeSyncIntervalHours, setScrapeSyncIntervalHours] = useState("12");
  const [defaultSearchCountry, setDefaultSearchCountry] = useState("Brazil");
  const [defaultSearchTermsText, setDefaultSearchTermsText] = useState("");
  const [inhireTenantsText, setInhireTenantsText] = useState("");

  // Estados de UI
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isCheckingLlm, setIsCheckingLlm] = useState(false);
  const [isTestingImap, setIsTestingImap] = useState(false);
  const [isSyncingImap, setIsSyncingImap] = useState(false);
  const [testResult, setTestResult] = useState<EmailTestConnectionResponse | null>(null);
  const [syncReport, setSyncReport] = useState<EmailSyncReport | null>(null);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const isMountedRef = useRef(true);

  const applySettingsToForm = useCallback((data: AppSettingsRead) => {
    setSettings(data);
    setGeminiModel(data.gemini_model);
    setGroqModel(data.groq_model);
    setOllamaBaseUrl(data.ollama_base_url);
    setOllamaModel(data.ollama_model);
    setGeminiKeyInput("");
    setGroqKeyInput("");
    setClearGeminiKey(false);
    setClearGroqKey(false);

    setImapEnabled(data.imap_enabled);
    setImapHost(data.imap_host);
    setImapPort(String(data.imap_port));
    setImapUser(data.imap_user);
    setImapPasswordInput("");
    setClearImapPassword(false);
    setImapSyncIntervalMinutes(String(data.imap_sync_interval_minutes));
    setImapLookbackDays(String(data.imap_lookback_days));

    setSchedulerEnabled(data.scheduler_enabled);
    setScrapeSyncIntervalHours(String(data.scrape_sync_interval_hours));
    setDefaultSearchCountry(data.default_search_country);
    setDefaultSearchTermsText(data.default_search_terms.join("\n"));
    setInhireTenantsText(data.inhire_tenants.join("\n"));
  }, []);

  const loadAll = useCallback(
    async (signal?: AbortSignal) => {
      setIsLoading(true);
      try {
        const [cfg, llm, imap, events] = await Promise.all([
          getAppSettings(signal),
          getLlmProvidersStatus(signal).catch(() => null),
          getImapStatus(signal).catch(() => null),
          listEmailEvents(12, signal).catch(() => []),
        ]);
        if (!isMountedRef.current || signal?.aborted) {
          return;
        }
        applySettingsToForm(cfg);
        setProvidersStatus(llm);
        setImapStatus(imap);
        setEmailEvents(events);
      } catch (err: unknown) {
        if (isMountedRef.current && !isAbortError(err)) {
          setFeedback({
            kind: "error",
            text:
              err instanceof Error ? err.message : "Erro ao carregar configurações do sistema.",
          });
        }
      } finally {
        if (isMountedRef.current && !signal?.aborted) {
          setIsLoading(false);
        }
      }
    },
    [applySettingsToForm],
  );

  useEffect(() => {
    isMountedRef.current = true;
    const controller = new AbortController();
    void loadAll(controller.signal);
    return () => {
      isMountedRef.current = false;
      controller.abort();
    };
  }, [loadAll]);

  async function handleSaveSettings(event: FormEvent) {
    event.preventDefault();
    setIsSaving(true);
    setFeedback(null);

    const parsedImapPort = Number.parseInt(imapPort, 10);
    const parsedImapInterval = Number.parseInt(imapSyncIntervalMinutes, 10);
    const parsedLookback = Number.parseInt(imapLookbackDays, 10);
    const parsedScrapeHours = Number.parseInt(scrapeSyncIntervalHours, 10);

    const payload: AppSettingsUpdate = {
      gemini_model: geminiModel.trim() || "gemini-2.5-flash",
      groq_model: groqModel.trim() || "llama-3.3-70b-versatile",
      ollama_base_url: ollamaBaseUrl.trim() || "http://localhost:11434",
      ollama_model: ollamaModel.trim() || "qwen2.5:7b",
      imap_enabled: imapEnabled,
      imap_host: imapHost.trim() || "imap.gmail.com",
      imap_port: Number.isNaN(parsedImapPort) ? 993 : parsedImapPort,
      imap_user: imapUser.trim(),
      imap_sync_interval_minutes: Number.isNaN(parsedImapInterval) ? 30 : parsedImapInterval,
      imap_lookback_days: Number.isNaN(parsedLookback) ? 30 : parsedLookback,
      scheduler_enabled: schedulerEnabled,
      scrape_sync_interval_hours: Number.isNaN(parsedScrapeHours) ? 12 : parsedScrapeHours,
      default_search_country: defaultSearchCountry.trim() || "Brazil",
      default_search_terms: parseLinesList(defaultSearchTermsText),
      inhire_tenants: parseLinesList(inhireTenantsText),
    };

    if (clearGeminiKey) {
      payload.clear_gemini_api_key = true;
    } else if (geminiKeyInput.trim()) {
      payload.gemini_api_key = geminiKeyInput.trim();
    }

    if (clearGroqKey) {
      payload.clear_groq_api_key = true;
    } else if (groqKeyInput.trim()) {
      payload.groq_api_key = groqKeyInput.trim();
    }

    if (clearImapPassword) {
      payload.clear_imap_app_password = true;
    } else if (imapPasswordInput.trim()) {
      payload.imap_app_password = imapPasswordInput.trim();
    }

    try {
      const saved = await updateAppSettings(payload);
      applySettingsToForm(saved);
      const [llm, imap] = await Promise.all([
        getLlmProvidersStatus().catch(() => null),
        getImapStatus().catch(() => null),
      ]);
      setProvidersStatus(llm);
      setImapStatus(imap);
      setFeedback({
        kind: "success",
        text: "Configurações salvas no .env local e agendadores atualizados com segurança.",
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao salvar configurações.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function handleRefreshLlmStatus() {
    setIsCheckingLlm(true);
    try {
      const llm = await getLlmProvidersStatus();
      setProvidersStatus(llm);
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao verificar provedores LLM.",
      });
    } finally {
      setIsCheckingLlm(false);
    }
  }

  async function handleTestImap() {
    setIsTestingImap(true);
    setTestResult(null);
    setFeedback(null);
    const parsedPort = Number.parseInt(imapPort, 10);
    try {
      const result = await testImapConnection({
        imap_host: imapHost.trim() || undefined,
        imap_port: Number.isNaN(parsedPort) ? undefined : parsedPort,
        imap_user: imapUser.trim() || undefined,
        imap_app_password: imapPasswordInput.trim() || undefined,
      });
      setTestResult(result);
    } catch (err: unknown) {
      setTestResult({
        ok: false,
        host: imapHost,
        port: Number.isNaN(parsedPort) ? 993 : parsedPort,
        readonly_verified: false,
        inbox_message_count: null,
        message: err instanceof Error ? err.message : "Falha ao testar conexão IMAP.",
      });
    } finally {
      setIsTestingImap(false);
    }
  }

  async function handleSyncImapNow() {
    setIsSyncingImap(true);
    setSyncReport(null);
    setFeedback(null);
    const parsedLookback = Number.parseInt(imapLookbackDays, 10);
    try {
      const report = await syncImapEmailsNow({
        lookback_days: Number.isNaN(parsedLookback) ? 30 : parsedLookback,
      });
      setSyncReport(report);
      const [statusData, events] = await Promise.all([
        getImapStatus().catch(() => null),
        listEmailEvents(12).catch(() => []),
      ]);
      setImapStatus(statusData);
      setEmailEvents(events);
      setFeedback({
        kind: "success",
        text: `Sincronização IMAP concluída: ${report.scanned_messages} analisado(s), ${report.classified_count} classificado(s), ${report.applications_updated} atualizado(s) e ${report.applications_created} novo(s) card(s).`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao sincronizar caixa IMAP.",
      });
    } finally {
      setIsSyncingImap(false);
    }
  }

  if (isLoading) {
    return (
      <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
        <Loader2 className="mr-2 h-5 w-5 animate-spin text-slate-500" />
        <span>Carregando configurações e status dos provedores...</span>
      </div>
    );
  }

  return (
    <form onSubmit={handleSaveSettings} className="space-y-6">
      <FeedbackBanner feedback={feedback} />

      {/* Barra superior com resumo de salvamento */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-xs">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
          <ShieldCheck className="h-4 w-4 text-emerald-600" />
          <span>
            Chaves e Senhas de App são armazenadas apenas no arquivo{" "}
            <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-slate-800">
              .env
            </code>{" "}
            local e retornam sempre mascaradas pela API.
          </span>
        </div>
        <button
          type="submit"
          disabled={isSaving}
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
        >
          {isSaving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
          <span>{isSaving ? "Salvando..." : "Salvar Configurações"}</span>
        </button>
      </div>

      {/* Seção 1: Motor de IA Custo Zero */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Cpu className="h-4 w-4 text-slate-700" />
              <span>Motor de IA Custo Zero (Gemini Free → Groq Free → Ollama Local)</span>
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Ordem automática de fallback com zero custos de API: se um provedor atingir cota (429)
              ou timeout, o roteador aciona o próximo automaticamente.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void handleRefreshLlmStatus()}
            disabled={isCheckingLlm}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            {isCheckingLlm ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" />
            )}
            <span>Verificar Provedores</span>
          </button>
        </div>

        {providersStatus && (
          <div className="mb-4 grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            {providersStatus.providers.map((item) => {
              const ready = item.provider === "ollama" ? Boolean(item.reachable) : item.configured;
              return (
                <div
                  key={item.provider}
                  className={`rounded-lg border px-3 py-2.5 text-xs ${
                    ready
                      ? "border-emerald-200 bg-emerald-50/70 text-emerald-950"
                      : "border-slate-200 bg-slate-50 text-slate-600"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">
                      {PROVIDER_NAMES[item.provider] ?? item.provider}
                    </span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                        ready
                          ? "bg-emerald-100 text-emerald-800"
                          : "bg-slate-200 text-slate-600"
                      }`}
                    >
                      {item.provider === "ollama"
                        ? item.reachable
                          ? "Online"
                          : "Offline"
                        : item.configured
                          ? "Configurada"
                          : "Pendente"}
                    </span>
                  </div>
                  <p className="mt-1 truncate font-mono text-[11px] opacity-80">{item.model}</p>
                </div>
              );
            })}
          </div>
        )}

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          {/* Gemini Free */}
          <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                <KeyRound className="h-3.5 w-3.5 text-slate-600" />
                <span>1º Gemini Free Tier</span>
              </span>
              {settings?.gemini_api_key_configured && !clearGeminiKey ? (
                <span className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-mono text-[10px] text-emerald-800">
                  {settings.gemini_api_key_masked}
                </span>
              ) : (
                <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                  {clearGeminiKey ? "Será removida" : "Não configurada"}
                </span>
              )}
            </div>

            <div>
              <label
                htmlFor="settings-gemini-key"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                GEMINI_API_KEY
              </label>
              <div className="flex gap-1.5">
                <div className="relative flex-1">
                  <input
                    id="settings-gemini-key"
                    type={showGeminiKey ? "text" : "password"}
                    value={geminiKeyInput}
                    onChange={(event) => {
                      setGeminiKeyInput(event.target.value);
                      if (clearGeminiKey) setClearGeminiKey(false);
                    }}
                    placeholder={
                      settings?.gemini_api_key_configured
                        ? "Deixe vazio para manter atual"
                        : "Cole sua chave Gemini gratuita"
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 pr-8 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowGeminiKey((v) => !v)}
                    className="absolute inset-y-0 right-2 flex items-center text-slate-400 hover:text-slate-700"
                    aria-label={showGeminiKey ? "Ocultar chave Gemini" : "Exibir chave Gemini"}
                    title={showGeminiKey ? "Ocultar chave" : "Exibir chave digitada"}
                  >
                    {showGeminiKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  </button>
                </div>
                {settings?.gemini_api_key_configured && !clearGeminiKey && (
                  <button
                    type="button"
                    onClick={() => {
                      setClearGeminiKey(true);
                      setGeminiKeyInput("");
                    }}
                    aria-label="Remover chave Gemini salva ao salvar"
                    title="Remover chave salva ao salvar"
                    className="rounded-lg border border-rose-200 bg-white px-2 text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>

            <div>
              <label
                htmlFor="settings-gemini-model"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                Modelo Gemini
              </label>
              <input
                id="settings-gemini-model"
                type="text"
                value={geminiModel}
                onChange={(event) => setGeminiModel(event.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Groq Free */}
          <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                <KeyRound className="h-3.5 w-3.5 text-slate-600" />
                <span>2º Groq Free Tier</span>
              </span>
              {settings?.groq_api_key_configured && !clearGroqKey ? (
                <span className="rounded border border-emerald-200 bg-emerald-50 px-2 py-0.5 font-mono text-[10px] text-emerald-800">
                  {settings.groq_api_key_masked}
                </span>
              ) : (
                <span className="rounded border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                  {clearGroqKey ? "Será removida" : "Não configurada"}
                </span>
              )}
            </div>

            <div>
              <label
                htmlFor="settings-groq-key"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                GROQ_API_KEY
              </label>
              <div className="flex gap-1.5">
                <div className="relative flex-1">
                  <input
                    id="settings-groq-key"
                    type={showGroqKey ? "text" : "password"}
                    value={groqKeyInput}
                    onChange={(event) => {
                      setGroqKeyInput(event.target.value);
                      if (clearGroqKey) setClearGroqKey(false);
                    }}
                    placeholder={
                      settings?.groq_api_key_configured
                        ? "Deixe vazio para manter atual"
                        : "Cole sua chave Groq gratuita"
                    }
                    className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 pr-8 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowGroqKey((v) => !v)}
                    className="absolute inset-y-0 right-2 flex items-center text-slate-400 hover:text-slate-700"
                    aria-label={showGroqKey ? "Ocultar chave Groq" : "Exibir chave Groq"}
                    title={showGroqKey ? "Ocultar chave" : "Exibir chave digitada"}
                  >
                    {showGroqKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                  </button>
                </div>
                {settings?.groq_api_key_configured && !clearGroqKey && (
                  <button
                    type="button"
                    onClick={() => {
                      setClearGroqKey(true);
                      setGroqKeyInput("");
                    }}
                    aria-label="Remover chave Groq salva ao salvar"
                    title="Remover chave salva ao salvar"
                    className="rounded-lg border border-rose-200 bg-white px-2 text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </div>

            <div>
              <label
                htmlFor="settings-groq-model"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                Modelo Groq
              </label>
              <input
                id="settings-groq-model"
                type="text"
                value={groqModel}
                onChange={(event) => setGroqModel(event.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>
          </div>

          {/* Ollama Local */}
          <div className="space-y-3 rounded-lg border border-slate-200 bg-slate-50/60 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <span className="flex items-center gap-1.5 text-xs font-semibold text-slate-800">
                <Server className="h-3.5 w-3.5 text-slate-600" />
                <span>3º Ollama Local</span>
              </span>
              <span className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[10px] font-medium text-slate-600">
                Fallback Offline
              </span>
            </div>

            <div>
              <label
                htmlFor="settings-ollama-url"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                URL do Servidor Ollama
              </label>
              <input
                id="settings-ollama-url"
                type="url"
                value={ollamaBaseUrl}
                onChange={(event) => setOllamaBaseUrl(event.target.value)}
                placeholder="http://localhost:11434"
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>

            <div>
              <label
                htmlFor="settings-ollama-model"
                className="mb-1 block text-[11px] font-medium text-slate-700"
              >
                Modelo Ollama
              </label>
              <input
                id="settings-ollama-model"
                type="text"
                value={ollamaModel}
                onChange={(event) => setOllamaModel(event.target.value)}
                placeholder="qwen2.5:7b"
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-mono text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Seção 2: IMAP Read-Only */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
          <div>
            <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
              <Mail className="h-4 w-4 text-slate-700" />
              <span>Rastreamento Automático de E-mails (IMAP Somente Leitura)</span>
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Sincroniza retornos de RH e plataformas ATS diretamente no Painel Kanban sem alterar
              sua caixa de entrada.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void handleTestImap()}
              disabled={isTestingImap}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              {isTestingImap ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Wifi className="h-3.5 w-3.5" />
              )}
              <span>Testar Conexão (Read-Only)</span>
            </button>
            <button
              type="button"
              onClick={() => void handleSyncImapNow()}
              disabled={isSyncingImap}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isSyncingImap ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <MailCheck className="h-3.5 w-3.5" />
              )}
              <span>Sincronizar E-mails Agora</span>
            </button>
          </div>
        </div>

        {/* Garantia explícita de privacidade */}
        <div className="mb-4 flex items-start gap-2.5 rounded-lg border border-emerald-200 bg-emerald-50/70 px-3.5 py-2.5 text-xs text-emerald-950">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
          <span>
            <strong>Modo Somente Leitura e Pré-Filtro Local Ativos:</strong> a conexão utiliza
            exclusivamente <code className="font-mono">INBOX (readonly=True)</code> e{" "}
            <code className="font-mono">BODY.PEEK[]</code> (jamais marca e-mails como lidos ou
            move mensagens). Apenas e-mails relacionados a ATS, empresas do Kanban ou termos de
            recrutamento são encaminhados para classificação.
          </span>
        </div>

        {/* Presets rápidos de provedores */}
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-slate-600">Predefinições rápidas:</span>
          {IMAP_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => {
                setImapHost(preset.host);
                setImapPort(String(preset.port));
                setActivePresetHint(preset.hint);
              }}
              className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                imapHost === preset.host
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {preset.label}
            </button>
          ))}
          {activePresetHint && (
            <span className="text-[11px] text-slate-600">{activePresetHint}</span>
          )}
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="sm:col-span-2">
            <label
              htmlFor="settings-imap-host"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Servidor IMAP
            </label>
            <input
              id="settings-imap-host"
              type="text"
              value={imapHost}
              onChange={(event) => setImapHost(event.target.value)}
              placeholder="imap.gmail.com"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="settings-imap-port"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Porta SSL
            </label>
            <input
              id="settings-imap-port"
              type="number"
              min={1}
              max={65535}
              value={imapPort}
              onChange={(event) => setImapPort(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="flex items-end pb-1">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-800">
              <input
                type="checkbox"
                checked={imapEnabled}
                onChange={(event) => setImapEnabled(event.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"
              />
              <span>Ativar sincronização automática</span>
            </label>
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="settings-imap-user"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              E-mail de acesso IMAP
            </label>
            <input
              id="settings-imap-user"
              type="email"
              value={imapUser}
              onChange={(event) => setImapUser(event.target.value)}
              placeholder="seu.email@gmail.com"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <div className="mb-1 flex items-center justify-between gap-2">
              <label
                htmlFor="settings-imap-password"
                className="text-xs font-medium text-slate-700"
              >
                Senha de App (App Password)
              </label>
              {settings?.imap_app_password_configured && !clearImapPassword ? (
                <span className="rounded border border-emerald-200 bg-emerald-50 px-1.5 py-0.5 font-mono text-[10px] text-emerald-800">
                  {settings.imap_app_password_masked}
                </span>
              ) : (
                <span className="text-[10px] text-slate-500">
                  {clearImapPassword ? "Será removida ao salvar" : "Não configurada"}
                </span>
              )}
            </div>
            <div className="flex gap-1.5">
              <div className="relative flex-1">
                <input
                  id="settings-imap-password"
                  type={showImapPassword ? "text" : "password"}
                  value={imapPasswordInput}
                  onChange={(event) => {
                    setImapPasswordInput(event.target.value);
                    if (clearImapPassword) setClearImapPassword(false);
                  }}
                  placeholder={
                    settings?.imap_app_password_configured
                      ? "Deixe vazio para manter a Senha de App atual"
                      : "Cole a Senha de App (16 caracteres no Gmail)"
                  }
                  className="w-full rounded-lg border border-slate-300 px-3 py-1.5 pr-8 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowImapPassword((v) => !v)}
                  className="absolute inset-y-0 right-2 flex items-center text-slate-400 hover:text-slate-700"
                  aria-label={showImapPassword ? "Ocultar senha IMAP" : "Exibir senha IMAP"}
                  title={showImapPassword ? "Ocultar senha" : "Exibir senha digitada"}
                >
                  {showImapPassword ? (
                    <EyeOff className="h-3.5 w-3.5" />
                  ) : (
                    <Eye className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
              {settings?.imap_app_password_configured && !clearImapPassword && (
                <button
                  type="button"
                  onClick={() => {
                    setClearImapPassword(true);
                    setImapPasswordInput("");
                  }}
                  aria-label="Remover senha de app IMAP salva"
                  title="Remover senha salva"
                  className="rounded-lg border border-rose-200 bg-white px-2.5 text-rose-700 hover:bg-rose-50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          </div>

          <div>
            <label
              htmlFor="settings-imap-interval"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Intervalo de checagem (min)
            </label>
            <input
              id="settings-imap-interval"
              type="number"
              min={5}
              max={1440}
              value={imapSyncIntervalMinutes}
              onChange={(event) => setImapSyncIntervalMinutes(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="settings-imap-lookback"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Janela retroativa (dias)
            </label>
            <input
              id="settings-imap-lookback"
              type="number"
              min={1}
              max={180}
              value={imapLookbackDays}
              onChange={(event) => setImapLookbackDays(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="flex flex-col justify-center rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600 sm:col-span-2">
            <span>
              Última execução:{" "}
              <strong className="text-slate-900">
                {imapStatus?.last_run_at ? formatDateTimeBRT(imapStatus.last_run_at) : "Nunca executada"}
              </strong>
            </span>
            <span>
              Próxima checagem:{" "}
              <strong className="text-slate-900">
                {imapStatus?.next_run_at
                  ? formatDateTimeBRT(imapStatus.next_run_at)
                  : imapEnabled
                    ? "Após salvar configurações"
                    : "Agendamento desativado"}
              </strong>
            </span>
          </div>
        </div>

        {/* Resultado de Teste de Conexão ou Relatório de Sync */}
        {testResult && (
          <div
            className={`mt-4 flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs ${
              testResult.ok
                ? "border-emerald-200 bg-emerald-50 text-emerald-900"
                : "border-rose-200 bg-rose-50 text-rose-900"
            }`}
          >
            {testResult.ok ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
            )}
            <div>
              <p className="font-semibold">{testResult.message}</p>
              {testResult.ok && (
                <p className="mt-0.5 text-[11px] opacity-90">
                  Servidor {testResult.host}:{testResult.port} •{" "}
                  {testResult.inbox_message_count ?? 0} mensagens na INBOX • modo{" "}
                  {testResult.readonly_verified ? "somente leitura verificado" : "somente leitura"}
                </p>
              )}
            </div>
          </div>
        )}

        {syncReport && (
          <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-xs text-slate-800">
            <p className="font-semibold text-slate-900">Resultado da última sincronização manual:</p>
            <p className="mt-1 text-[11px] text-slate-700">
              Mensagens na janela: {syncReport.scanned_messages} • Já processadas:{" "}
              {syncReport.already_processed_skipped} • Barradas pelo pré-filtro de privacidade:{" "}
              {syncReport.privacy_filtered_skipped} • Classificadas: {syncReport.classified_count} •
              Atualizadas: {syncReport.applications_updated} • Criadas:{" "}
              {syncReport.applications_created}
            </p>
            {syncReport.warnings.length > 0 && (
              <p className="mt-1 text-[11px] text-amber-800">
                Avisos: {syncReport.warnings.join(" | ")}
              </p>
            )}
          </div>
        )}

        {/* Histórico recente de e-mails classificados */}
        {emailEvents.length > 0 && (
          <div className="mt-5 border-t border-slate-100 pt-4">
            <h3 className="mb-2.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
              Últimos E-mails de Processo Seletivo Classificados ({emailEvents.length})
            </h3>
            <div className="max-h-60 divide-y divide-slate-100 overflow-y-auto rounded-lg border border-slate-200">
              {emailEvents.map((ev) => (
                <div
                  key={ev.id}
                  className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                >
                  <div className="min-w-0 flex-1">
                    <p className="truncate font-medium text-slate-900">
                      {ev.company_name} — {ev.subject}
                    </p>
                    <p className="truncate text-[11px] text-slate-500">
                      {ev.sender_email} • Recebido em {formatDateTimeBRT(ev.received_at)}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <span className="rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                      {getStatusLabel(ev.detected_status)} ({Math.round(ev.confidence_score * 100)}%)
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* Seção 3: Preferências Padrão de Coleta Radar BR */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 border-b border-slate-100 pb-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-900">
            <Search className="h-4 w-4 text-slate-700" />
            <span>Preferências Padrão do Radar de Vagas Brasil</span>
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Define termos padrão, intervalo automático de coleta e empresas parceiras monitoradas na
            Inhire.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="flex items-center pt-1">
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-800">
              <input
                type="checkbox"
                checked={schedulerEnabled}
                onChange={(event) => setSchedulerEnabled(event.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-500"
              />
              <span>Ativar coleta agendada de vagas</span>
            </label>
          </div>

          <div>
            <label
              htmlFor="settings-scrape-hours"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Intervalo de coleta (horas)
            </label>
            <input
              id="settings-scrape-hours"
              type="number"
              min={1}
              max={168}
              value={scrapeSyncIntervalHours}
              onChange={(event) => setScrapeSyncIntervalHours(event.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="settings-search-country"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              País / Mercado (JobSpy)
            </label>
            <input
              id="settings-search-country"
              type="text"
              value={defaultSearchCountry}
              onChange={(event) => setDefaultSearchCountry(event.target.value)}
              placeholder="Brazil"
              className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="sm:col-span-2">
            <label
              htmlFor="settings-search-terms"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Termos de busca padrão (um por linha ou separados por vírgula)
            </label>
            <textarea
              id="settings-search-terms"
              rows={3}
              value={defaultSearchTermsText}
              onChange={(event) => setDefaultSearchTermsText(event.target.value)}
              placeholder={"Desenvolvedor Backend Python\nEngenheiro de Dados\nAnalista de Dados"}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label
              htmlFor="settings-inhire-tenants"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Slugs Inhire monitorados (um por linha)
            </label>
            <textarea
              id="settings-inhire-tenants"
              rows={3}
              value={inhireTenantsText}
              onChange={(event) => setInhireTenantsText(event.target.value)}
              placeholder={"empresa-exemplo\noutro-tenant"}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 font-mono text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>
        </div>
      </section>
    </form>
  );
}
