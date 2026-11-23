import { useEffect, useState } from "react";
import { BookOpen, CheckCircle2, Info, ShieldCheck, Users, X } from "lucide-react";
import { useEscapeKey } from "../../utils/useEscapeKey";
import {
  HELP_CONTENT_BY_SECTION,
  HELP_SECTION_ORDER,
  type HelpSectionId,
} from "./helpContent";

interface HelpModalProps {
  isOpen: boolean;
  section: HelpSectionId;
  onClose: () => void;
}

export function HelpModal({ isOpen, section, onClose }: HelpModalProps) {
  const [viewedSection, setViewedSection] = useState<HelpSectionId>(section);

  useEffect(() => {
    if (isOpen) {
      setViewedSection(section);
    }
  }, [isOpen, section]);

  useEscapeKey(isOpen, onClose);

  if (!isOpen) {
    return null;
  }

  const content = HELP_CONTENT_BY_SECTION[viewedSection];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="help-modal-title"
      onClick={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-900 text-white">
              <BookOpen className="h-4 w-4" />
            </div>
            <div>
              <h2 id="help-modal-title" className="text-base font-semibold text-slate-900">
                {content.title}
              </h2>
              <p className="text-xs text-slate-500">
                Guia rápido de uso e proteção de dados do WorkPass
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Fechar guia de ajuda"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 flex flex-wrap gap-1.5" role="tablist" aria-label="Guias por tela">
          {HELP_SECTION_ORDER.map((itemId) => {
            const item = HELP_CONTENT_BY_SECTION[itemId];
            const isSelected = viewedSection === itemId;
            return (
              <button
                key={itemId}
                type="button"
                role="tab"
                aria-selected={isSelected}
                onClick={() => setViewedSection(itemId)}
                className={`rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
                  isSelected
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {item.navLabel}
              </button>
            );
          })}
        </div>

        <div className="mt-5 space-y-4">
          <section className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-700">
              <Info className="h-4 w-4 text-slate-700" />
              <span>Para que serve esta tela</span>
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">{content.purpose}</p>
          </section>

          <section className="rounded-xl border border-slate-200 bg-white p-4">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-slate-700">
              <CheckCircle2 className="h-4 w-4 text-emerald-700" />
              <span>Passo a passo rápido</span>
            </h3>
            <ol className="mt-3 space-y-2.5">
              {content.steps.map((step, idx) => (
                <li key={idx} className="flex items-start gap-2.5 text-sm text-slate-700">
                  <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-900 text-[11px] font-semibold text-white">
                    {idx + 1}
                  </span>
                  <span className="leading-relaxed">{step}</span>
                </li>
              ))}
            </ol>
          </section>

          <section className="rounded-xl border border-sky-200 bg-sky-50/70 p-4">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-sky-900">
              <Users className="h-4 w-4 text-sky-700" />
              <span>Dica para uso em dupla / múltiplas áreas</span>
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-sky-950">{content.duoTip}</p>
          </section>

          <section className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
            <h3 className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wide text-emerald-900">
              <ShieldCheck className="h-4 w-4 text-emerald-700" />
              <span>Como o sistema protege seus dados</span>
            </h3>
            <p className="mt-2 text-xs leading-relaxed text-emerald-950">{content.privacyNote}</p>
          </section>
        </div>

        <div className="mt-6 flex justify-end border-t border-slate-200 pt-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Entendi
          </button>
        </div>
      </div>
    </div>
  );
}
