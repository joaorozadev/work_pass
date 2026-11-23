import { useEffect, useRef, useState } from "react";
import { Check, Copy, MessageSquare } from "lucide-react";

interface MessagesTabPanelProps {
  recruiterPitch: string;
  whyCompanyAnswer: string;
  onChangeRecruiterPitch: (value: string) => void;
  onChangeWhyCompanyAnswer: (value: string) => void;
}

export function MessagesTabPanel({
  recruiterPitch,
  whyCompanyAnswer,
  onChangeRecruiterPitch,
  onChangeWhyCompanyAnswer,
}: MessagesTabPanelProps) {
  const [copiedField, setCopiedField] = useState<"pitch" | "why" | null>(null);
  const copyTimerRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
    };
  }, []);

  async function handleCopy(field: "pitch" | "why", value: string) {
    if (!value.trim()) {
      return;
    }
    try {
      await navigator.clipboard.writeText(value);
      setCopiedField(field);
      if (copyTimerRef.current !== null) {
        window.clearTimeout(copyTimerRef.current);
      }
      copyTimerRef.current = window.setTimeout(() => {
        setCopiedField((prev) => (prev === field ? null : prev));
        copyTimerRef.current = null;
      }, 2000);
    } catch {
      // Fallback silencioso caso permissoes de clipboard nao estejam ativas
    }
  }

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <label
            htmlFor="studio-recruiter-pitch"
            className="flex items-center gap-1.5 text-xs font-semibold text-slate-900"
          >
            <MessageSquare className="h-3.5 w-3.5 text-slate-600" />
            <span>Abordagem para Recrutador (LinkedIn / InMail / Gupy)</span>
          </label>
          <button
            type="button"
            disabled={!recruiterPitch.trim()}
            onClick={() => handleCopy("pitch", recruiterPitch)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          >
            {copiedField === "pitch" ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
                <span className="text-emerald-700">Copiado</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                <span>Copiar texto</span>
              </>
            )}
          </button>
        </div>
        <textarea
          id="studio-recruiter-pitch"
          rows={5}
          value={recruiterPitch}
          onChange={(event) => onChangeRecruiterPitch(event.target.value)}
          placeholder="Gere ou edite aqui a mensagem direta para abordar a pessoa recrutadora."
          className="w-full rounded-lg border border-slate-300 bg-white p-3 text-xs leading-relaxed text-slate-900 focus:border-slate-500 focus:outline-none"
        />
        <p className="mt-1 text-right text-[11px] text-slate-500 tabular-nums">
          {recruiterPitch.length} caracteres
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
        <div className="mb-2 flex items-center justify-between gap-2">
          <label
            htmlFor="studio-why-company"
            className="flex items-center gap-1.5 text-xs font-semibold text-slate-900"
          >
            <MessageSquare className="h-3.5 w-3.5 text-slate-600" />
            <span>Resposta: &quot;Por que você quer trabalhar nesta empresa?&quot;</span>
          </label>
          <button
            type="button"
            disabled={!whyCompanyAnswer.trim()}
            onClick={() => handleCopy("why", whyCompanyAnswer)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
          >
            {copiedField === "why" ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
                <span className="text-emerald-700">Copiado</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                <span>Copiar texto</span>
              </>
            )}
          </button>
        </div>
        <textarea
          id="studio-why-company"
          rows={5}
          value={whyCompanyAnswer}
          onChange={(event) => onChangeWhyCompanyAnswer(event.target.value)}
          placeholder="Resposta personalizada pronta para formulários da Gupy, Inhire e entrevistas."
          className="w-full rounded-lg border border-slate-300 bg-white p-3 text-xs leading-relaxed text-slate-900 focus:border-slate-500 focus:outline-none"
        />
        <p className="mt-1 text-right text-[11px] text-slate-500 tabular-nums">
          {whyCompanyAnswer.length} caracteres
        </p>
      </div>
    </div>
  );
}
