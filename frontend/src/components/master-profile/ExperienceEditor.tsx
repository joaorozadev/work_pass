import { Plus, Trash2 } from "lucide-react";
import type { ExperienceItem } from "../../types/masterProfile";
import { TagListInput } from "./TagListInput";

interface ExperienceEditorProps {
  experiences: ExperienceItem[];
  onChange: (next: ExperienceItem[]) => void;
}

function createEmptyExperience(): ExperienceItem {
  return {
    company: "",
    role: "",
    start_date: "",
    end_date: null,
    is_current: false,
    location: null,
    technologies: [],
    bullets: [""],
  };
}

export function ExperienceEditor({ experiences, onChange }: ExperienceEditorProps) {
  function updateAt(index: number, patch: Partial<ExperienceItem>) {
    onChange(
      experiences.map((item, idx) => (idx === index ? { ...item, ...patch } : item)),
    );
  }

  function removeAt(index: number) {
    onChange(experiences.filter((_, idx) => idx !== index));
  }

  function updateBullet(expIndex: number, bulletIndex: number, value: string) {
    const target = experiences[expIndex];
    const nextBullets = target.bullets.map((bullet, idx) =>
      idx === bulletIndex ? value : bullet,
    );
    updateAt(expIndex, { bullets: nextBullets });
  }

  function addBullet(expIndex: number) {
    const target = experiences[expIndex];
    updateAt(expIndex, { bullets: [...target.bullets, ""] });
  }

  function removeBullet(expIndex: number, bulletIndex: number) {
    const target = experiences[expIndex];
    updateAt(expIndex, {
      bullets: target.bullets.filter((_, idx) => idx !== bulletIndex),
    });
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            Experiências Profissionais
          </h3>
          <p className="text-xs text-slate-600">
            Registre apenas empresas, períodos e realizações reais para garantir adaptação fiel.
          </p>
        </div>
        <button
          type="button"
          onClick={() => onChange([...experiences, createEmptyExperience()])}
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Adicionar Experiência</span>
        </button>
      </div>

      {experiences.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
          Nenhuma experiência cadastrada ainda neste perfil.
        </div>
      ) : (
        experiences.map((exp, idx) => (
          <div
            key={idx}
            className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Experiência #{idx + 1}
              </span>
              <button
                type="button"
                onClick={() => removeAt(idx)}
                className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Remover</span>
              </button>
            </div>

            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label htmlFor={`exp-role-${idx}`} className="block text-xs font-medium text-slate-700">Cargo *</label>
                <input
                  id={`exp-role-${idx}`}
                  type="text"
                  required
                  value={exp.role}
                  onChange={(e) => updateAt(idx, { role: e.target.value })}
                  placeholder="Ex.: Analista Financeiro, Desenvolvedor Júnior, Coordenador"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor={`exp-company-${idx}`} className="block text-xs font-medium text-slate-700">Empresa *</label>
                <input
                  id={`exp-company-${idx}`}
                  type="text"
                  required
                  value={exp.company}
                  onChange={(e) => updateAt(idx, { company: e.target.value })}
                  placeholder="Ex.: Nome da Empresa ou Instituição"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor={`exp-start-${idx}`} className="block text-xs font-medium text-slate-700">Início *</label>
                <input
                  id={`exp-start-${idx}`}
                  type="text"
                  required
                  value={exp.start_date}
                  onChange={(e) => updateAt(idx, { start_date: e.target.value })}
                  placeholder="Ex.: 2023-03 ou Mar 2023"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <div className="flex items-center justify-between">
                  <label htmlFor={`exp-end-${idx}`} className="block text-xs font-medium text-slate-700">Fim</label>
                  <label className="inline-flex items-center gap-1.5 text-xs text-slate-700">
                    <input
                      type="checkbox"
                      checked={exp.is_current}
                      onChange={(e) =>
                        updateAt(idx, {
                          is_current: e.target.checked,
                          end_date: e.target.checked ? null : exp.end_date,
                        })
                      }
                      className="rounded border-slate-300"
                    />
                    <span>Emprego atual</span>
                  </label>
                </div>
                <input
                  id={`exp-end-${idx}`}
                  type="text"
                  disabled={exp.is_current}
                  value={exp.is_current ? "Atual" : (exp.end_date ?? "")}
                  onChange={(e) => updateAt(idx, { end_date: e.target.value || null })}
                  placeholder="Ex.: 2025-12"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm disabled:bg-slate-100 disabled:text-slate-500 focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div className="md:col-span-2">
                <label htmlFor={`exp-location-${idx}`} className="block text-xs font-medium text-slate-700">Localização</label>
                <input
                  id={`exp-location-${idx}`}
                  type="text"
                  value={exp.location ?? ""}
                  onChange={(e) => updateAt(idx, { location: e.target.value || null })}
                  placeholder="Ex.: São Paulo, SP (Remoto)"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>
            </div>

            <TagListInput
              label="Ferramentas, sistemas ou competências utilizadas"
              placeholder="Digite e pressione Enter (ex.: Python, Excel Avançado, Gestão de Projetos)"
              values={exp.technologies}
              onChange={(technologies) => updateAt(idx, { technologies })}
            />

            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="block text-xs font-medium text-slate-700">
                  Realizações e Responsabilidades (Tópicos)
                </span>
                <button
                  type="button"
                  onClick={() => addBullet(idx)}
                  className="inline-flex items-center gap-1 text-xs font-medium text-slate-700 hover:text-slate-900"
                >
                  <Plus className="h-3.5 w-3.5" />
                  <span>Adicionar tópico</span>
                </button>
              </div>
              {exp.bullets.map((bullet, bulletIdx) => (
                <div key={bulletIdx} className="flex gap-2">
                  <input
                    type="text"
                    aria-label={`Tópico ${bulletIdx + 1} da experiência ${idx + 1}`}
                    value={bullet}
                    onChange={(e) => updateBullet(idx, bulletIdx, e.target.value)}
                    placeholder="Ex.: Otimizou processos internos reduzindo o tempo de entrega em 30%..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => removeBullet(idx, bulletIdx)}
                    aria-label="Remover tópico"
                    className="rounded-lg border border-slate-200 px-2 text-slate-500 hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        ))
      )}
    </div>
  );
}
