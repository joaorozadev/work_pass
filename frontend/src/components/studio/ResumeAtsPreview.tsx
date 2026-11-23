import { AlertCircle, FileCheck2, Loader2, RefreshCw } from "lucide-react";
import { RESUME_TEMPLATE_STYLES, type ResumeTemplateStyle } from "../../types/tailoredResume";

interface ResumeAtsPreviewProps {
  htmlPreview: string;
  templateStyle?: ResumeTemplateStyle;
  savedTemplateStyle?: ResumeTemplateStyle;
  hasUnsavedChanges?: boolean;
  isSaving?: boolean;
  compactLayout?: boolean;
  onSaveChanges?: () => void;
}

export function ResumeAtsPreview({
  htmlPreview,
  templateStyle = "classic",
  savedTemplateStyle = templateStyle,
  hasUnsavedChanges = false,
  isSaving = false,
  compactLayout = false,
  onSaveChanges,
}: ResumeAtsPreviewProps) {
  const activeStyleMeta =
    RESUME_TEMPLATE_STYLES.find((item) => item.value === savedTemplateStyle) ??
    RESUME_TEMPLATE_STYLES[0];
  const draftStyleMeta =
    RESUME_TEMPLATE_STYLES.find((item) => item.value === templateStyle) ??
    RESUME_TEMPLATE_STYLES[0];
  const hasStyleMismatch = templateStyle !== savedTemplateStyle;
  const showPendingNotice = hasUnsavedChanges || hasStyleMismatch;

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
        <span className="inline-flex items-center gap-1.5 font-medium">
          <FileCheck2 className="h-4 w-4 shrink-0 text-emerald-700" />
          <span>
            Layout ATS-Clean (Coluna única) • Estilo na prévia:{" "}
            <strong className="font-semibold text-slate-900">{activeStyleMeta.label}</strong>
          </span>
        </span>
        {!showPendingNotice && (
          <span className="text-[11px] text-slate-500">Prévia sincronizada com PDF/DOCX</span>
        )}
      </div>

      {showPendingNotice && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-950">
          <span className="inline-flex items-center gap-1.5">
            <AlertCircle className="h-4 w-4 shrink-0 text-amber-700" />
            <span>
              {hasStyleMismatch
                ? `Estilo "${draftStyleMeta.label}" selecionado no rascunho. Salve para atualizar a prévia e os arquivos.`
                : "Há alterações pendentes no editor. Salve para atualizar a prévia e os arquivos PDF/DOCX."}
            </span>
          </span>
          {onSaveChanges && (
            <button
              type="button"
              disabled={isSaving}
              onClick={onSaveChanges}
              className="inline-flex shrink-0 items-center gap-1 rounded-md border border-amber-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-amber-900 hover:bg-amber-100 disabled:opacity-50"
            >
              {isSaving ? (
                <Loader2 className="h-3 w-3 animate-spin" />
              ) : (
                <RefreshCw className="h-3 w-3" />
              )}
              <span>Atualizar prévia</span>
            </button>
          )}
        </div>
      )}

      <iframe
        title="Prévia do Currículo ATS-Clean"
        srcDoc={htmlPreview}
        sandbox=""
        className={`w-full rounded-xl border border-slate-200 bg-white shadow-inner ${
          compactLayout ? "h-[700px]" : "h-[680px]"
        }`}
      />
    </div>
  );
}
