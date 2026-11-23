import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  BarChart3,
  Lightbulb,
  Loader2,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import type { TailoredAtsBreakdown } from "../../types/tailoredResume";

interface AtsDiagnosticsCardProps {
  scoreBefore: number;
  scoreAfter: number;
  breakdown?: TailoredAtsBreakdown;
  isOptimizing: boolean;
  isBusy?: boolean;
  hasUnsavedChanges?: boolean;
  onOptimizeAts: (focusInstructions: string | null) => void;
}

const PILLARS: {
  key: keyof Omit<TailoredAtsBreakdown, "recommendations">;
  label: string;
  weightLabel: string;
}[] = [
  { key: "hard_skills_score", label: "Competências", weightLabel: "45%" },
  { key: "title_match_score", label: "Cargo/Nível", weightLabel: "25%" },
  { key: "domain_keywords_score", label: "Contexto e Domínio", weightLabel: "20%" },
  { key: "structure_score", label: "Estrutura", weightLabel: "10%" },
];

function getBarTone(score: number): { bar: string; text: string } {
  if (score >= 75) {
    return { bar: "bg-emerald-600", text: "text-emerald-800" };
  }
  if (score >= 50) {
    return { bar: "bg-amber-500", text: "text-amber-800" };
  }
  return { bar: "bg-rose-500", text: "text-rose-800" };
}

export function AtsDiagnosticsCard({
  scoreBefore,
  scoreAfter,
  breakdown,
  isOptimizing,
  isBusy = false,
  hasUnsavedChanges = false,
  onOptimizeAts,
}: AtsDiagnosticsCardProps) {
  const [focusInstructions, setFocusInstructions] = useState("");

  const effectiveBreakdown: TailoredAtsBreakdown = breakdown ?? {
    hard_skills_score: 0,
    title_match_score: 0,
    domain_keywords_score: 0,
    structure_score: 0,
    recommendations: [],
  };

  const delta = scoreAfter - scoreBefore;
  const recommendations = effectiveBreakdown.recommendations;

  function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (isOptimizing || isBusy) {
      return;
    }
    onOptimizeAts(focusInstructions.trim() || null);
  }

  return (
    <section
      aria-label="Diagnóstico ATS nos 4 pilares"
      className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
            <BarChart3 className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-sm font-semibold text-slate-900">
              Diagnóstico ATS nos 4 Pilares
            </h2>
            <p className="inline-flex items-center gap-1 text-[11px] text-slate-500">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
              <span>Cálculo determinístico e melhoria 100% ancorada no Perfil Mestre</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5">
          <div className="text-center">
            <span className="block text-[10px] font-medium uppercase text-slate-500">Original</span>
            <span className="text-xs font-semibold text-slate-700 tabular-nums">
              {scoreBefore}%
            </span>
          </div>
          <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
          <div className="text-center">
            <span className="block text-[10px] font-medium uppercase text-emerald-700">Atual</span>
            <span className="text-sm font-bold text-slate-900 tabular-nums">{scoreAfter}%</span>
          </div>
          {delta !== 0 && (
            <span
              className={`ml-1 inline-flex items-center gap-0.5 rounded-md px-2 py-0.5 text-[11px] font-semibold tabular-nums ${
                delta > 0
                  ? "bg-emerald-100 text-emerald-800"
                  : "bg-amber-100 text-amber-800"
              }`}
            >
              <TrendingUp className="h-3 w-3" />
              <span>{delta > 0 ? `+${delta}` : delta} pts</span>
            </span>
          )}
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {PILLARS.map((pillar) => {
          const score = Math.max(0, Math.min(100, Math.round(effectiveBreakdown[pillar.key] ?? 0)));
          const tone = getBarTone(score);
          return (
            <div
              key={pillar.key}
              className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-2.5"
            >
              <div className="mb-1.5 flex items-center justify-between gap-1.5">
                <span className="text-[11px] font-medium text-slate-700">
                  {pillar.label}{" "}
                  <span className="text-[10px] text-slate-500">({pillar.weightLabel})</span>
                </span>
                <span className={`text-xs font-bold tabular-nums ${tone.text}`}>{score}%</span>
              </div>
              <div
                className="h-1.5 w-full overflow-hidden rounded-full bg-slate-200"
                role="progressbar"
                aria-label={`${pillar.label} (${pillar.weightLabel})`}
                aria-valuenow={score}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div
                  className={`h-full rounded-full transition-all ${tone.bar}`}
                  style={{ width: `${score}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      {recommendations.length > 0 && (
        <div className="mt-3 rounded-lg border border-slate-200/80 bg-slate-50 px-3 py-2.5">
          <p className="mb-1 flex items-center gap-1.5 text-[11px] font-semibold text-slate-800">
            <Lightbulb className="h-3.5 w-3.5 text-amber-600" />
            <span>Recomendações práticas para este currículo</span>
          </p>
          <ul className="list-disc space-y-0.5 pl-4 text-[11px] leading-relaxed text-slate-600">
            {recommendations.map((rec, index) => (
              <li key={index}>{rec}</li>
            ))}
          </ul>
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-3 flex flex-col gap-2 sm:flex-row sm:items-center">
        <div className="flex-1">
          <label htmlFor="ats-optimize-focus" className="sr-only">
            Foco opcional para otimização ATS
          </label>
          <input
            id="ats-optimize-focus"
            type="text"
            maxLength={600}
            value={focusInstructions}
            onChange={(event) => setFocusInstructions(event.target.value)}
            disabled={isOptimizing || isBusy}
            placeholder="Foco opcional (ex.: destacar gestão de entregas, indicadores ou sistemas reais)"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none disabled:bg-slate-50"
          />
        </div>
        <button
          type="submit"
          disabled={isOptimizing || isBusy}
          className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {isOptimizing ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Otimizando pilares ATS...</span>
            </>
          ) : (
            <>
              <Sparkles className="h-3.5 w-3.5" />
              <span>Otimizar para maior ATS</span>
            </>
          )}
        </button>
      </form>

      {hasUnsavedChanges && (
        <p className="mt-1.5 text-[11px] text-amber-700">
          Alterações manuais pendentes no editor serão salvas automaticamente antes da otimização.
        </p>
      )}
    </section>
  );
}
