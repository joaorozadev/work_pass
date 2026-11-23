import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Briefcase,
  Check,
  Copy,
  HelpCircle,
  Loader2,
  MessageSquareQuote,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { generateInterviewPrep } from "../../services/applications";
import type {
  InterviewPrepRead,
  InterviewQuestionCategory,
} from "../../types/application";
import type { MasterProfileRead } from "../../types/masterProfile";
import { formatDateTimeBRT } from "../../utils/date";

interface InterviewPrepPanelProps {
  applicationId: string;
  companyName: string;
  roleTitle: string;
  linkedProfileId: string | null;
  profiles: MasterProfileRead[];
  initialPrep: InterviewPrepRead | null;
  onPrepUpdated: (prep: InterviewPrepRead) => void;
}

const CATEGORY_META: Record<
  InterviewQuestionCategory,
  { label: string; badgeClasses: string }
> = {
  tecnica: {
    label: "Técnica",
    badgeClasses: "border-indigo-200 bg-indigo-50 text-indigo-800",
  },
  comportamental: {
    label: "Comportamental",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
  },
  projeto: {
    label: "Projeto",
    badgeClasses: "border-violet-200 bg-violet-50 text-violet-800",
  },
  negocio: {
    label: "Negócio",
    badgeClasses: "border-amber-200 bg-amber-50 text-amber-800",
  },
};

const FOCUS_PRESETS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "", label: "Roteiro completo (equilibrado)" },
  { value: "Conversa inicial com RH e alinhamento cultural", label: "Conversa com RH" },
  { value: "Foco em entrevista técnica e resolução de problemas", label: "Entrevista técnica" },
  { value: "Estudo de caso, projetos reais e entregas", label: "Projetos e entregas" },
  { value: "Entrevista com liderança, prioridades e impacto no negócio", label: "Liderança e negócio" },
];

export function InterviewPrepPanel({
  applicationId,
  companyName,
  roleTitle,
  linkedProfileId,
  profiles,
  initialPrep,
  onPrepUpdated,
}: InterviewPrepPanelProps) {
  const [prep, setPrep] = useState<InterviewPrepRead | null>(initialPrep);
  const [selectedProfileId, setSelectedProfileId] = useState<string>(linkedProfileId ?? "");
  const [focusPreset, setFocusPreset] = useState<string>("");
  const [customFocus, setCustomFocus] = useState<string>("");
  const [isGenerating, setIsGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [copyError, setCopyError] = useState<string | null>(null);

  const isMountedRef = useRef(true);
  const requestSeqRef = useRef(0);
  const copyTimerRef = useRef<number | null>(null);

  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
        copyTimerRef.current = null;
      }
    };
  }, []);

  useEffect(() => {
    setPrep(initialPrep);
    setError(null);
    setCopyError(null);
    setCopiedKey(null);
  }, [applicationId, initialPrep]);

  useEffect(() => {
    setSelectedProfileId(linkedProfileId ?? "");
  }, [applicationId, linkedProfileId]);

  function scheduleCopyReset(key: string) {
    setCopiedKey(key);
    setCopyError(null);
    if (copyTimerRef.current !== null) {
      window.clearTimeout(copyTimerRef.current);
    }
    copyTimerRef.current = window.setTimeout(() => {
      if (isMountedRef.current) {
        setCopiedKey(null);
      }
      copyTimerRef.current = null;
    }, 2200);
  }

  async function handleCopyText(key: string, text: string) {
    if (!navigator.clipboard || typeof navigator.clipboard.writeText !== "function") {
      setCopyError("A cópia automática não está disponível neste navegador.");
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      if (isMountedRef.current) {
        scheduleCopyReset(key);
      }
    } catch {
      if (isMountedRef.current) {
        setCopyError("Não foi possível copiar para a área de transferência.");
      }
    }
  }

  async function handleGenerate() {
    const reqSeq = ++requestSeqRef.current;
    setIsGenerating(true);
    setError(null);

    const combinedFocus = [focusPreset.trim(), customFocus.trim()]
      .filter(Boolean)
      .join(". ")
      .slice(0, 600);

    try {
      const result = await generateInterviewPrep(applicationId, {
        master_profile_id: selectedProfileId || null,
        focus_notes: combinedFocus || null,
      });
      if (!isMountedRef.current || reqSeq !== requestSeqRef.current) {
        return;
      }
      setPrep(result);
      onPrepUpdated(result);
    } catch (err: unknown) {
      if (!isMountedRef.current || reqSeq !== requestSeqRef.current) {
        return;
      }
      setError(
        err instanceof Error
          ? err.message
          : "Erro ao gerar roteiro de preparação para entrevista.",
      );
    } finally {
      if (isMountedRef.current && reqSeq === requestSeqRef.current) {
        setIsGenerating(false);
      }
    }
  }

  return (
    <div className="space-y-5">
      <section className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <Sparkles className="h-4 w-4 text-slate-700" />
              <span>Preparação para Entrevista com IA Factual</span>
            </h3>
            <p className="text-xs text-slate-600">
              Gera perguntas prováveis e roteiros no método STAR ancorados exclusivamente nas
              experiências reais do seu Perfil Mestre para{" "}
              <span className="font-medium text-slate-800">{roleTitle}</span> ({companyName}).
            </p>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label
              htmlFor="interview-prep-profile"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Perfil / Candidato de referência
            </label>
            <select
              id="interview-prep-profile"
              value={selectedProfileId}
              onChange={(event) => setSelectedProfileId(event.target.value)}
              disabled={isGenerating}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none disabled:opacity-60"
            >
              <option value="">Automático (perfil do card ou padrão)</option>
              {profiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.profile_name}
                  {profile.is_default ? " (Padrão)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="interview-prep-focus-preset"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Foco da entrevista (opcional)
            </label>
            <select
              id="interview-prep-focus-preset"
              value={focusPreset}
              onChange={(event) => setFocusPreset(event.target.value)}
              disabled={isGenerating}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none disabled:opacity-60"
            >
              {FOCUS_PRESETS.map((preset) => (
                <option key={preset.label} value={preset.value}>
                  {preset.label}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-end">
          <div className="flex-1">
            <label
              htmlFor="interview-prep-custom-focus"
              className="mb-1 block text-xs font-medium text-slate-700"
            >
              Observação adicional de foco (opcional)
            </label>
            <input
              id="interview-prep-custom-focus"
              type="text"
              maxLength={400}
              value={customFocus}
              onChange={(event) => setCustomFocus(event.target.value)}
              disabled={isGenerating}
              placeholder="Ex.: Entrevista com gerente da área, reforçar projetos de atendimento ou dados..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none disabled:opacity-60"
            />
          </div>

          <button
            type="button"
            disabled={isGenerating}
            onClick={handleGenerate}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
          >
            {isGenerating ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : prep ? (
              <RefreshCw className="h-3.5 w-3.5" />
            ) : (
              <Sparkles className="h-3.5 w-3.5" />
            )}
            <span>
              {isGenerating
                ? "Gerando roteiro..."
                : prep
                  ? "Atualizar Roteiro com IA"
                  : "Gerar Roteiro com IA"}
            </span>
          </button>
        </div>
      </section>

      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {copyError && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{copyError}</span>
        </div>
      )}

      {!prep ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center">
          <MessageSquareQuote className="mx-auto h-7 w-7 text-slate-400" />
          <p className="mt-2 text-xs font-semibold text-slate-800">
            Nenhum roteiro gerado para esta candidatura ainda
          </p>
          <p className="mx-auto mt-1 max-w-md text-[11px] leading-relaxed text-slate-500">
            Clique em &quot;Gerar Roteiro com IA&quot; para receber perguntas prováveis, respostas no
            método STAR baseadas no seu histórico real e sugestões para conversar com o recrutador.
          </p>
        </div>
      ) : (
        <div className="space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs">
            <div className="flex items-center gap-2 text-slate-700">
              <ShieldCheck className="h-4 w-4 text-emerald-600" />
              <span>Roteiro ancorado no Perfil Mestre</span>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-500">
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                Motor: {prep.llm_provider_used}
              </span>
              <span>Gerado em {formatDateTimeBRT(prep.generated_at)}</span>
            </div>
          </div>

          {prep.role_summary && (
            <section className="rounded-xl border border-slate-200 bg-white p-4">
              <h4 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
                Estratégia Geral da Entrevista
              </h4>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-800">
                {prep.role_summary}
              </p>
            </section>
          )}

          {prep.anti_hallucination_warnings.length > 0 && (
            <section className="rounded-xl border border-amber-200 bg-amber-50/70 p-4">
              <h4 className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0" />
                <span>Ajustes de Integridade Factual Aplicados</span>
              </h4>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-[11px] text-amber-900">
                {prep.anti_hallucination_warnings.map((warning, idx) => (
                  <li key={`${warning}-${idx}`}>{warning}</li>
                ))}
              </ul>
            </section>
          )}

          <section className="space-y-3">
            <h4 className="text-sm font-semibold text-slate-900">
              Perguntas Prováveis e Roteiro STAR ({prep.questions.length})
            </h4>
            <div className="space-y-3">
              {prep.questions.map((item, idx) => {
                const catMeta = CATEGORY_META[item.category] ?? {
                  label: item.category,
                  badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
                };
                return (
                  <article
                    key={`${item.question}-${idx}`}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${catMeta.badgeClasses}`}
                      >
                        {catMeta.label}
                      </span>
                      {item.grounded_experience_ref && (
                        <span className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[10px] font-medium text-slate-700">
                          <Briefcase className="h-3 w-3 text-slate-500" />
                          <span>Baseado em: {item.grounded_experience_ref}</span>
                        </span>
                      )}
                    </div>

                    <h5 className="mt-2.5 text-xs font-semibold text-slate-900">
                      {idx + 1}. {item.question}
                    </h5>

                    <div className="mt-2.5 space-y-2 text-xs">
                      <div className="rounded-lg bg-slate-50 px-3 py-2">
                        <p className="text-[11px] font-semibold text-slate-600">
                          Por que costumam perguntar isso
                        </p>
                        <p className="mt-0.5 leading-relaxed text-slate-700">{item.why_asked}</p>
                      </div>

                      <div className="rounded-lg border border-slate-200/80 bg-white px-3 py-2">
                        <p className="text-[11px] font-semibold text-slate-700">
                          Roteiro de resposta (método STAR)
                        </p>
                        <p className="mt-0.5 leading-relaxed whitespace-pre-line text-slate-800">
                          {item.suggested_star_outline}
                        </p>
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          <section className="space-y-2.5 rounded-xl border border-slate-200 bg-white p-4">
            <h4 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
              <HelpCircle className="h-4 w-4 text-slate-600" />
              <span>Orientações sobre Lacunas da Vaga</span>
            </h4>
            {prep.gaps_preparation_tips.length === 0 ? (
              <p className="text-xs text-slate-500">
                Nenhuma lacuna crítica apontada para esta candidatura com base no perfil selecionado.
              </p>
            ) : (
              <ul className="space-y-2">
                {prep.gaps_preparation_tips.map((tip, idx) => (
                  <li
                    key={`${tip}-${idx}`}
                    className="rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs leading-relaxed text-slate-700"
                  >
                    {tip}
                  </li>
                ))}
              </ul>
            )}
          </section>

          {prep.questions_to_ask_recruiter.length > 0 && (
            <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-slate-900">
                  Perguntas Estratégicas para Fazer ao Recrutador
                </h4>
                <button
                  type="button"
                  onClick={() =>
                    void handleCopyText(
                      "all",
                      prep.questions_to_ask_recruiter.map((q, i) => `${i + 1}. ${q}`).join("\n"),
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  {copiedKey === "all" ? (
                    <>
                      <Check className="h-3 w-3 text-emerald-600" />
                      <span className="text-emerald-700">Todas copiadas</span>
                    </>
                  ) : (
                    <>
                      <Copy className="h-3 w-3" />
                      <span>Copiar todas</span>
                    </>
                  )}
                </button>
              </div>

              <div className="space-y-2">
                {prep.questions_to_ask_recruiter.map((question, idx) => {
                  const itemKey = `recruiter-${idx}`;
                  const isCopied = copiedKey === itemKey;
                  return (
                    <div
                      key={`${question}-${idx}`}
                      className="flex items-start justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2.5 text-xs"
                    >
                      <p className="leading-relaxed text-slate-800">{question}</p>
                      <button
                        type="button"
                        onClick={() => void handleCopyText(itemKey, question)}
                        aria-label={`Copiar pergunta ${idx + 1} para o recrutador`}
                        className="inline-flex shrink-0 items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-100"
                      >
                        {isCopied ? (
                          <>
                            <Check className="h-3 w-3 text-emerald-600" />
                            <span className="text-emerald-700">Copiada</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" />
                            <span>Copiar</span>
                          </>
                        )}
                      </button>
                    </div>
                  );
                })}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
