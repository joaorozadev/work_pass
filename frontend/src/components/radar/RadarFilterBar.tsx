import { RefreshCw, RotateCcw, Search, SlidersHorizontal } from "lucide-react";
import {
  BRAZIL_STATE_OPTIONS,
  COLLECTABLE_SOURCES,
  JOB_POSTED_DAYS_OPTIONS,
  JOB_SAVED_FILTER_OPTIONS,
  JOB_SORT_OPTIONS,
  JOB_SOURCE_LABELS,
  SENIORITY_OPTIONS,
  WORK_MODEL_LABELS,
  type JobSavedFilter,
  type JobSortBy,
  type JobSource,
  type WorkModel,
} from "../../types/jobPosting";
import type { MasterProfileRead } from "../../types/masterProfile";
import type { JobListFilters } from "../../services/jobs";

interface RadarFilterBarProps {
  filters: JobListFilters;
  profiles: MasterProfileRead[];
  selectedProfileId: string | null;
  isBusy: boolean;
  isRescoring: boolean;
  onFiltersChange: (next: JobListFilters) => void;
  onProfileChange: (profileId: string | null) => void;
  onRescoreDatabase: () => void;
  onResetFilters: () => void;
}

function countActiveFilters(filters: JobListFilters): number {
  let count = 0;
  if (filters.search?.trim()) count += 1;
  if (filters.source) count += 1;
  if (filters.work_model) count += 1;
  if (filters.seniority) count += 1;
  if (filters.state) count += 1;
  if (typeof filters.posted_days === "number" && filters.posted_days > 0) count += 1;
  if (filters.saved_status && filters.saved_status !== "all") count += 1;
  if (typeof filters.min_score === "number" && filters.min_score > 0) count += 1;
  if (filters.has_salary) count += 1;
  if (filters.include_hidden) count += 1;
  if (filters.sort_by && filters.sort_by !== "score_desc") count += 1;
  return count;
}

export function RadarFilterBar({
  filters,
  profiles,
  selectedProfileId,
  isBusy,
  isRescoring,
  onFiltersChange,
  onProfileChange,
  onRescoreDatabase,
  onResetFilters,
}: RadarFilterBarProps) {
  const activeCount = countActiveFilters(filters);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <SlidersHorizontal className="h-4 w-4 text-slate-600" />
          <span>Filtros e Comparação por Perfil</span>
          {activeCount > 0 && (
            <span className="rounded-full bg-slate-900 px-2 py-0.5 text-[11px] font-medium text-white">
              {activeCount} {activeCount === 1 ? "ativo" : "ativos"}
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label
            htmlFor="radar-profile-select"
            className="text-xs font-medium text-slate-600"
          >
            Perfil avaliado:
          </label>
          <select
            id="radar-profile-select"
            value={selectedProfileId ?? ""}
            disabled={isBusy || profiles.length === 0}
            onChange={(e) => onProfileChange(e.target.value || null)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-800 focus:border-slate-900 focus:outline-none"
          >
            {profiles.length === 0 && <option value="">Nenhum perfil cadastrado</option>}
            {profiles.map((profile) => (
              <option key={profile.id} value={profile.id}>
                {profile.profile_name}
                {profile.is_default ? " (Padrão)" : ""}
              </option>
            ))}
          </select>

          <button
            type="button"
            disabled={isBusy || isRescoring || profiles.length === 0}
            onClick={onRescoreDatabase}
            title="Persistir no banco os scores calculados para o perfil selecionado"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isRescoring ? "animate-spin" : ""}`} />
            <span>{isRescoring ? "Recalculando..." : "Fixar Scores do Perfil"}</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-6">
        <div className="lg:col-span-2">
          <label
            htmlFor="radar-search-input"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Busca por título, empresa ou palavra-chave
          </label>
          <div className="relative">
            <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
            <input
              id="radar-search-input"
              type="text"
              value={filters.search ?? ""}
              onChange={(e) =>
                onFiltersChange({ ...filters, search: e.target.value, offset: 0 })
              }
              placeholder="Ex.: Analista, Python, Excel, Empresa..."
              className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
            />
          </div>
        </div>

        <div>
          <label
            htmlFor="radar-source-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Portal
          </label>
          <select
            id="radar-source-select"
            value={filters.source ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                source: (e.target.value as JobSource | "") || "",
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="">Todos os portais</option>
            {COLLECTABLE_SOURCES.map((src) => (
              <option key={src} value={src}>
                {JOB_SOURCE_LABELS[src]}
              </option>
            ))}
            <option value="MANUAL_URL">{JOB_SOURCE_LABELS.MANUAL_URL}</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="radar-work-model-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Modalidade
          </label>
          <select
            id="radar-work-model-select"
            value={filters.work_model ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                work_model: (e.target.value as WorkModel | "") || "",
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="">Todas</option>
            <option value="REMOTE">{WORK_MODEL_LABELS.REMOTE}</option>
            <option value="HYBRID">{WORK_MODEL_LABELS.HYBRID}</option>
            <option value="ONSITE">{WORK_MODEL_LABELS.ONSITE}</option>
            <option value="UNSPECIFIED">{WORK_MODEL_LABELS.UNSPECIFIED}</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="radar-seniority-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Senioridade
          </label>
          <select
            id="radar-seniority-select"
            value={filters.seniority ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                seniority: e.target.value,
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="">Todas</option>
            {SENIORITY_OPTIONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="radar-state-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Estado (UF)
          </label>
          <select
            id="radar-state-select"
            value={filters.state ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                state: e.target.value,
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="">Todos os estados</option>
            {BRAZIL_STATE_OPTIONS.map((uf) => (
              <option key={uf.value} value={uf.value}>
                {uf.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label
            htmlFor="radar-posted-days-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Período
          </label>
          <select
            id="radar-posted-days-select"
            value={filters.posted_days ?? ""}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                posted_days: e.target.value ? Number(e.target.value) : null,
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value="">Qualquer período</option>
            {JOB_POSTED_DAYS_OPTIONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="radar-saved-status-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Status no Kanban
          </label>
          <select
            id="radar-saved-status-select"
            value={filters.saved_status ?? "all"}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                saved_status: (e.target.value as JobSavedFilter) || "all",
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            {JOB_SAVED_FILTER_OPTIONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label
            htmlFor="min-score-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Score ATS mínimo
          </label>
          <select
            id="min-score-select"
            value={filters.min_score ?? 0}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                min_score: Number(e.target.value),
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            <option value={0}>Qualquer (0%+)</option>
            <option value={40}>40%+</option>
            <option value={60}>60%+</option>
            <option value={75}>75%+ (Alta aderência)</option>
          </select>
        </div>

        <div>
          <label
            htmlFor="radar-sort-by-select"
            className="mb-1 block text-xs font-medium text-slate-600"
          >
            Ordenar por
          </label>
          <select
            id="radar-sort-by-select"
            value={filters.sort_by ?? "score_desc"}
            onChange={(e) =>
              onFiltersChange({
                ...filters,
                sort_by: (e.target.value as JobSortBy) || "score_desc",
                offset: 0,
              })
            }
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-slate-900 focus:outline-none"
          >
            {JOB_SORT_OPTIONS.map((item) => (
              <option key={item.value} value={item.value}>
                {item.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
        <div className="flex flex-wrap items-center gap-4">
          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(filters.has_salary)}
              onChange={(e) =>
                onFiltersChange({
                  ...filters,
                  has_salary: e.target.checked,
                  offset: 0,
                })
              }
              className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
            />
            <span>Com faixa salarial informada</span>
          </label>

          <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-medium text-slate-700">
            <input
              type="checkbox"
              checked={Boolean(filters.include_hidden)}
              onChange={(e) =>
                onFiltersChange({
                  ...filters,
                  include_hidden: e.target.checked,
                  offset: 0,
                })
              }
              className="h-4 w-4 rounded border-slate-300 text-slate-900 focus:ring-slate-900"
            />
            <span>Mostrar vagas ocultas</span>
          </label>
        </div>

        <button
          type="button"
          disabled={activeCount === 0}
          onClick={onResetFilters}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-slate-900 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <RotateCcw className="h-3.5 w-3.5" />
          <span>Limpar filtros</span>
        </button>
      </div>
    </section>
  );
}
