import { Plus, Trash2 } from "lucide-react";
import type { EducationItem } from "../../types/masterProfile";

interface EducationEditorProps {
  education: EducationItem[];
  onChange: (next: EducationItem[]) => void;
}

export function EducationEditor({ education, onChange }: EducationEditorProps) {
  function updateAt(index: number, patch: Partial<EducationItem>) {
    onChange(education.map((item, idx) => (idx === index ? { ...item, ...patch } : item)));
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">Formação Acadêmica</h3>
          <p className="text-xs text-slate-600">
            Graduações, tecnólogos e pós-graduações reais.
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            onChange([
              ...education,
              { institution: "", degree: "", field: "", start_date: null, end_date: null },
            ])
          }
          className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Adicionar Formação</span>
        </button>
      </div>

      {education.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm text-slate-500">
          Nenhuma formação cadastrada ainda.
        </div>
      ) : (
        education.map((edu, idx) => (
          <div
            key={idx}
            className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-2">
              <span className="text-xs font-semibold uppercase text-slate-500">
                Formação #{idx + 1}
              </span>
              <button
                type="button"
                onClick={() => onChange(education.filter((_, i) => i !== idx))}
                className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Remover</span>
              </button>
            </div>
            <div className="grid gap-4 md:grid-cols-2">
              <div>
                <label htmlFor={`edu-institution-${idx}`} className="block text-xs font-medium text-slate-700">Instituição *</label>
                <input
                  id={`edu-institution-${idx}`}
                  type="text"
                  required
                  value={edu.institution}
                  onChange={(e) => updateAt(idx, { institution: e.target.value })}
                  placeholder="Ex.: USP / FIAP / UNICAMP"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor={`edu-degree-${idx}`} className="block text-xs font-medium text-slate-700">Grau *</label>
                <input
                  id={`edu-degree-${idx}`}
                  type="text"
                  required
                  value={edu.degree}
                  onChange={(e) => updateAt(idx, { degree: e.target.value })}
                  placeholder="Ex.: Bacharelado / Tecnólogo / Pós-graduação"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor={`edu-field-${idx}`} className="block text-xs font-medium text-slate-700">Curso / Área</label>
                <input
                  id={`edu-field-${idx}`}
                  type="text"
                  value={edu.field}
                  onChange={(e) => updateAt(idx, { field: e.target.value })}
                  placeholder="Ex.: Ciência da Computação"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label htmlFor={`edu-start-${idx}`} className="block text-xs font-medium text-slate-700">Início</label>
                  <input
                    id={`edu-start-${idx}`}
                    type="text"
                    value={edu.start_date ?? ""}
                    onChange={(e) => updateAt(idx, { start_date: e.target.value || null })}
                    placeholder="Ex.: 2019"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor={`edu-end-${idx}`} className="block text-xs font-medium text-slate-700">Conclusão</label>
                  <input
                    id={`edu-end-${idx}`}
                    type="text"
                    value={edu.end_date ?? ""}
                    onChange={(e) => updateAt(idx, { end_date: e.target.value || null })}
                    placeholder="Ex.: 2023"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
              </div>
            </div>
          </div>
        ))
      )}
    </div>
  );
}
