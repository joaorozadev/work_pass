import { useCallback, useState, type FormEvent } from "react";
import { AlertCircle, Link2, Loader2, PlusCircle, X } from "lucide-react";
import { captureManualJob } from "../../services/jobs";
import {
  WORK_MODEL_LABELS,
  type JobPostingRead,
  type WorkModel,
} from "../../types/jobPosting";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface ManualCaptureModalProps {
  isOpen: boolean;
  selectedProfileId: string | null;
  onClose: () => void;
  onCaptured: (job: JobPostingRead) => void;
}

export function ManualCaptureModal({
  isOpen,
  selectedProfileId,
  onClose,
  onCaptured,
}: ManualCaptureModalProps) {
  const [url, setUrl] = useState("");
  const [title, setTitle] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [location, setLocation] = useState("");
  const [workModel, setWorkModel] = useState<WorkModel | "">("");
  const [rawText, setRawText] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const resetFields = useCallback(() => {
    setUrl("");
    setTitle("");
    setCompanyName("");
    setLocation("");
    setWorkModel("");
    setRawText("");
    setErrorMessage(null);
  }, []);

  const handleClose = useCallback(() => {
    if (isSubmitting) {
      return;
    }
    resetFields();
    onClose();
  }, [isSubmitting, onClose, resetFields]);

  useEscapeKey(isOpen && !isSubmitting, handleClose);

  if (!isOpen) {
    return null;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!url.trim() && !rawText.trim()) {
      setErrorMessage("Informe a URL da vaga ou cole o texto da descrição.");
      return;
    }

    setIsSubmitting(true);
    setErrorMessage(null);
    try {
      const created = await captureManualJob({
        url: url.trim() || null,
        raw_text: rawText.trim() || null,
        title: title.trim() || null,
        company_name: companyName.trim() || null,
        location: location.trim() || null,
        work_model: workModel || null,
        profile_id: selectedProfileId,
      });
      resetFields();
      onCaptured(created);
    } catch (err: unknown) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Não foi possível capturar a vaga informada.",
      );
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="capture-modal-title"
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between border-b border-slate-200 pb-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-slate-900 text-white">
              <Link2 className="h-4 w-4" />
            </div>
            <div>
              <h2 id="capture-modal-title" className="text-base font-semibold text-slate-900">
                Capturar Vaga por Link ou Texto
              </h2>
              <p className="text-xs text-slate-500">
                Compatível com Gupy, InHire, Programathor, Vagas.com, links de vagas ou texto colado.
              </p>
            </div>
          </div>

          <button
            type="button"
            disabled={isSubmitting}
            onClick={handleClose}
            aria-label="Fechar modal de captura manual"
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900 disabled:opacity-50"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="capture-url" className="block text-xs font-medium text-slate-700">
              URL pública da vaga (opcional se colar o texto abaixo)
            </label>
            <input
              id="capture-url"
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://empresa.gupy.io/jobs/... ou https://..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="capture-title" className="block text-xs font-medium text-slate-700">
                Título da vaga (opcional / override)
              </label>
              <input
                id="capture-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Ex.: Analista Administrativo, Desenvolvedor Júnior"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="capture-company" className="block text-xs font-medium text-slate-700">
                Empresa (opcional / override)
              </label>
              <input
                id="capture-company"
                type="text"
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="Ex.: Nome da empresa"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="capture-location" className="block text-xs font-medium text-slate-700">
                Localização (opcional)
              </label>
              <input
                id="capture-location"
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Ex.: São Paulo, SP"
                className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="capture-work-model" className="block text-xs font-medium text-slate-700">
                Modalidade (detecção automática se vazio)
              </label>
              <select
                id="capture-work-model"
                value={workModel}
                onChange={(e) => setWorkModel(e.target.value as WorkModel | "")}
                className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
              >
                <option value="">Detectar automaticamente</option>
                <option value="REMOTE">{WORK_MODEL_LABELS.REMOTE}</option>
                <option value="HYBRID">{WORK_MODEL_LABELS.HYBRID}</option>
                <option value="ONSITE">{WORK_MODEL_LABELS.ONSITE}</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="capture-raw-text" className="block text-xs font-medium text-slate-700">
              Texto / Descrição da vaga (recomendado se o site exigir login)
            </label>
            <textarea
              id="capture-raw-text"
              rows={6}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder="Cole aqui responsabilidades, requisitos e diferenciais da vaga..."
              className="mt-1.5 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>

          {errorMessage && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 border-t border-slate-200 pt-4">
            <button
              type="button"
              disabled={isSubmitting}
              onClick={handleClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span>Processando vaga...</span>
                </>
              ) : (
                <>
                  <PlusCircle className="h-4 w-4" />
                  <span>Extrair e Pontuar Vaga</span>
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
