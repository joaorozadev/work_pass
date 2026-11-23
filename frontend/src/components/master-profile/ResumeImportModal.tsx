import { useCallback, useState, type FormEvent } from "react";
import { AlertTriangle, CheckCircle2, FileUp, Loader2, X } from "lucide-react";
import { importProfileFromResume } from "../../services/masterProfiles";
import type { MasterProfileImportPreview } from "../../types/masterProfile";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface ResumeImportModalProps {
  isOpen: boolean;
  onClose: () => void;
  onApplyDraft: (preview: MasterProfileImportPreview) => void;
}

export function ResumeImportModal({
  isOpen,
  onClose,
  onApplyDraft,
}: ResumeImportModalProps) {
  const [profileName, setProfileName] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [preview, setPreview] = useState<MasterProfileImportPreview | null>(null);

  const handleResetAndClose = useCallback(() => {
    if (isLoading) {
      return;
    }
    setPreview(null);
    setErrorMessage(null);
    setSelectedFile(null);
    onClose();
  }, [isLoading, onClose]);

  useEscapeKey(isOpen && !isLoading, handleResetAndClose);

  if (!isOpen) {
    return null;
  }

  async function handleExtract(event: FormEvent) {
    event.preventDefault();
    if (!selectedFile) {
      setErrorMessage("Selecione um arquivo PDF ou DOCX para importar.");
      return;
    }

    setIsLoading(true);
    setErrorMessage(null);
    try {
      const result = await importProfileFromResume(selectedFile, profileName);
      setPreview(result);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error ? err.message : "Erro ao processar o arquivo enviado.",
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="import-modal-title"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div>
            <h2 id="import-modal-title" className="text-lg font-semibold text-slate-900">
              Importar Currículo Atual (PDF ou DOCX)
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Extração 100% determinística local para preencher o rascunho. Nada é salvo antes da sua revisão.
            </p>
          </div>
          <button
            type="button"
            onClick={handleResetAndClose}
            aria-label="Fechar modal"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleExtract} className="mt-5 space-y-4">
          <div>
            <label htmlFor="import-profile-name" className="block text-xs font-medium text-slate-700">
              Nome deste perfil
            </label>
            <input
              id="import-profile-name"
              type="text"
              value={profileName}
              onChange={(e) => setProfileName(e.target.value)}
              placeholder="Ex.: João - Desenvolvedor ou Maria - Financeiro"
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700">
              Arquivo de currículo (.pdf ou .docx, até 5 MB)
            </label>
            <label className="mt-1.5 flex cursor-pointer items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-4 py-6 text-sm text-slate-700 hover:border-slate-500 hover:bg-slate-100">
              <FileUp className="h-5 w-5 text-slate-500" />
              <span>
                {selectedFile
                  ? `Selecionado: ${selectedFile.name}`
                  : "Clique para escolher um PDF ou DOCX"}
              </span>
              <input
                type="file"
                accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0] ?? null;
                  setSelectedFile(file);
                  setPreview(null);
                  setErrorMessage(null);
                }}
              />
            </label>
          </div>

          {errorMessage && (
            <div className="flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={handleResetAndClose}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isLoading || !selectedFile}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isLoading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{isLoading ? "Extraindo..." : "Analisar Currículo"}</span>
            </button>
          </div>
        </form>

        {preview && (
          <div className="mt-6 space-y-4 border-t border-slate-200 pt-5">
            <div className="flex items-center gap-2 text-sm font-medium text-emerald-700">
              <CheckCircle2 className="h-4 w-4" />
              <span>
                Extração concluída: {preview.profile_draft.experiences.length} experiência(s) e{" "}
                {preview.profile_draft.education.length} formação(ões) detectadas.
              </span>
            </div>

            {preview.warnings.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50 p-3">
                <p className="text-xs font-semibold text-amber-900">
                  Pontos para revisar manualmente:
                </p>
                <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-amber-800">
                  {preview.warnings.map((warning, idx) => (
                    <li key={idx}>{warning}</li>
                  ))}
                </ul>
              </div>
            )}

            <div>
              <p className="text-xs font-medium text-slate-700">Prévia do texto extraído</p>
              <pre className="mt-1.5 max-h-40 overflow-y-auto whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                {preview.raw_text_preview}
              </pre>
            </div>

            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => {
                  onApplyDraft(preview);
                  handleResetAndClose();
                }}
                className="inline-flex items-center gap-2 rounded-lg bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Carregar Rascunho para Revisão</span>
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
