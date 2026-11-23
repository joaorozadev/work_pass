import { useEffect, useState, type FormEvent } from "react";
import { Loader2, Plus, X } from "lucide-react";
import { createManualApplication } from "../../services/applications";
import type {
  ApplicationCreatePayload,
  ApplicationDetailRead,
  ApplicationStatus,
} from "../../types/application";
import type { MasterProfileRead } from "../../types/masterProfile";
import {
  APPLICATION_STATUS_LABELS,
  ORDERED_APPLICATION_STATUSES,
} from "../../utils/applicationStatus";
import { fromDateTimeLocalBRT } from "../../utils/date";
import { useEscapeKey } from "../../utils/useEscapeKey";

interface NewApplicationModalProps {
  isOpen: boolean;
  profiles?: MasterProfileRead[];
  defaultProfileId?: string | null;
  onClose: () => void;
  onCreated: (created: ApplicationDetailRead) => void;
}

export function NewApplicationModal({
  isOpen,
  profiles = [],
  defaultProfileId = null,
  onClose,
  onCreated,
}: NewApplicationModalProps) {
  const [companyName, setCompanyName] = useState("");
  const [roleTitle, setRoleTitle] = useState("");
  const [platform, setPlatform] = useState("LinkedIn");
  const [jobUrl, setJobUrl] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("APPLIED");
  const [masterProfileId, setMasterProfileId] = useState<string>(defaultProfileId ?? "");
  const [nextActionLocal, setNextActionLocal] = useState("");
  const [notes, setNotes] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      setMasterProfileId(defaultProfileId ?? "");
      setError(null);
    }
  }, [isOpen, defaultProfileId]);

  useEscapeKey(isOpen && !isSubmitting, onClose);

  if (!isOpen) {
    return null;
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    if (!companyName.trim() || !roleTitle.trim()) {
      setError("Informe empresa e cargo da candidatura.");
      return;
    }

    setIsSubmitting(true);
    setError(null);
    const payload: ApplicationCreatePayload = {
      company_name: companyName.trim(),
      role_title: roleTitle.trim(),
      platform: platform.trim() || "Direto",
      job_url: jobUrl.trim() || null,
      status,
      master_profile_id: masterProfileId || null,
      next_action_date: nextActionLocal ? fromDateTimeLocalBRT(nextActionLocal) : null,
      notes: notes.trim() || null,
    };

    try {
      const created = await createManualApplication(payload);
      setCompanyName("");
      setRoleTitle("");
      setJobUrl("");
      setNextActionLocal("");
      setNotes("");
      onCreated(created);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro ao cadastrar candidatura.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="new-app-title"
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <h2 id="new-app-title" className="text-base font-semibold text-slate-900">
            Nova Candidatura Manual
          </h2>
          <button
            type="button"
            aria-label="Fechar modal"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-6">
          {error && (
            <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="new-app-company" className="mb-1 block text-xs font-medium text-slate-700">
                Empresa *
              </label>
              <input
                id="new-app-company"
                type="text"
                required
                value={companyName}
                onChange={(e) => setCompanyName(e.target.value)}
                placeholder="Ex.: Mercado Livre"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="new-app-role" className="mb-1 block text-xs font-medium text-slate-700">
                Cargo *
              </label>
              <input
                id="new-app-role"
                type="text"
                required
                value={roleTitle}
                onChange={(e) => setRoleTitle(e.target.value)}
                placeholder="Ex.: Analista Administrativo ou Desenvolvedor"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="new-app-profile" className="mb-1 block text-xs font-medium text-slate-700">
              Perfil / Candidato vinculado (opcional)
            </label>
            <select
              id="new-app-profile"
              value={masterProfileId}
              onChange={(e) => setMasterProfileId(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            >
              <option value="">Sem perfil vinculado</option>
              {profiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.profile_name}
                  {profile.is_default ? " (Padrão)" : ""}
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="new-app-status" className="mb-1 block text-xs font-medium text-slate-700">
                Etapa inicial
              </label>
              <select
                id="new-app-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
                className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              >
                {ORDERED_APPLICATION_STATUSES.map((st) => (
                  <option key={st} value={st}>
                    {APPLICATION_STATUS_LABELS[st]}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="new-app-platform" className="mb-1 block text-xs font-medium text-slate-700">
                Portal / Origem
              </label>
              <input
                id="new-app-platform"
                type="text"
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                placeholder="Gupy, LinkedIn, Direto..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>

            <div>
              <label htmlFor="new-app-next-action" className="mb-1 block text-xs font-medium text-slate-700">
                Próximo prazo (BRT)
              </label>
              <input
                id="new-app-next-action"
                type="datetime-local"
                value={nextActionLocal}
                onChange={(e) => setNextActionLocal(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label htmlFor="new-app-url" className="mb-1 block text-xs font-medium text-slate-700">
              Link da vaga (opcional)
            </label>
            <input
              id="new-app-url"
              type="url"
              value={jobUrl}
              onChange={(e) => setJobUrl(e.target.value)}
              placeholder="https://..."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="new-app-notes" className="mb-1 block text-xs font-medium text-slate-700">
              Anotações
            </label>
            <textarea
              id="new-app-notes"
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Pretensão salarial informada, indicação, detalhes do processo..."
              className="w-full rounded-lg border border-slate-300 p-2.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
            />
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isSubmitting ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Plus className="h-3.5 w-3.5" />
              )}
              <span>Adicionar no Kanban</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
