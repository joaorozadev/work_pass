import { useState } from "react";
import { Plus, Star, Trash2, Upload } from "lucide-react";
import type { MasterProfileRead } from "../../types/masterProfile";

interface ProfileSelectorBarProps {
  profiles: MasterProfileRead[];
  selectedProfileId: string | null;
  isNewDraft: boolean;
  isBusy: boolean;
  onSelectProfile: (profile: MasterProfileRead) => void;
  onStartNewProfile: () => void;
  onOpenImportModal: () => void;
  onSetDefault: (profileId: string) => void;
  onDeleteProfile: (profileId: string) => void;
}

export function ProfileSelectorBar({
  profiles,
  selectedProfileId,
  isNewDraft,
  isBusy,
  onSelectProfile,
  onStartNewProfile,
  onOpenImportModal,
  onSetDefault,
  onDeleteProfile,
}: ProfileSelectorBarProps) {
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const selectedProfile = profiles.find((item) => item.id === selectedProfileId) ?? null;

  return (
    <div className="mb-6 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {profiles.map((profile) => {
            const active = !isNewDraft && profile.id === selectedProfileId;
            return (
              <button
                key={profile.id}
                type="button"
                disabled={isBusy}
                onClick={() => {
                  setConfirmDeleteId(null);
                  onSelectProfile(profile);
                }}
                className={`inline-flex items-center gap-2 rounded-lg border px-3 py-1.5 text-sm font-medium transition ${
                  active
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                }`}
              >
                {profile.is_default && (
                  <Star
                    className={`h-3.5 w-3.5 ${
                      active ? "fill-amber-300 text-amber-300" : "fill-amber-500 text-amber-500"
                    }`}
                  />
                )}
                <span>{profile.profile_name}</span>
                {profile.target_role && (
                  <span
                    className={`text-xs ${active ? "text-slate-300" : "text-slate-500"}`}
                  >
                    ({profile.target_role})
                  </span>
                )}
              </button>
            );
          })}

          {isNewDraft && (
            <span className="inline-flex items-center rounded-lg border border-dashed border-slate-900 bg-slate-50 px-3 py-1.5 text-sm font-medium text-slate-900">
              Novo Perfil (rascunho não salvo)
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            disabled={isBusy}
            onClick={() => {
              setConfirmDeleteId(null);
              onOpenImportModal();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Upload className="h-4 w-4" />
            <span>Importar PDF/DOCX</span>
          </button>

          <button
            type="button"
            disabled={isBusy}
            onClick={() => {
              setConfirmDeleteId(null);
              onStartNewProfile();
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <Plus className="h-4 w-4" />
            <span>Novo Perfil</span>
          </button>
        </div>
      </div>

      {selectedProfile && !isNewDraft && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3 text-xs text-slate-600">
          <div className="flex items-center gap-3">
            {selectedProfile.is_default ? (
              <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                <Star className="h-3.5 w-3.5 fill-emerald-600 text-emerald-600" />
                <span>Perfil padrão ativo para cálculo ATS</span>
              </span>
            ) : (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => onSetDefault(selectedProfile.id)}
                className="inline-flex items-center gap-1 font-medium text-slate-700 hover:text-slate-900 underline"
              >
                <Star className="h-3.5 w-3.5" />
                <span>Definir como padrão</span>
              </button>
            )}
          </div>

          <div>
            {confirmDeleteId === selectedProfile.id ? (
              <div className="flex items-center gap-2">
                <span className="text-red-700 font-medium">
                  Confirmar exclusão de "{selectedProfile.profile_name}"?
                </span>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => {
                    setConfirmDeleteId(null);
                    onDeleteProfile(selectedProfile.id);
                  }}
                  className="rounded bg-red-600 px-2 py-1 font-medium text-white hover:bg-red-700"
                >
                  Excluir definitivamente
                </button>
                <button
                  type="button"
                  disabled={isBusy}
                  onClick={() => setConfirmDeleteId(null)}
                  className="rounded border border-slate-300 px-2 py-1 font-medium text-slate-700 hover:bg-slate-50"
                >
                  Cancelar
                </button>
              </div>
            ) : (
              <button
                type="button"
                disabled={isBusy}
                onClick={() => setConfirmDeleteId(selectedProfile.id)}
                className="inline-flex items-center gap-1 font-medium text-red-600 hover:text-red-700"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Excluir perfil</span>
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
