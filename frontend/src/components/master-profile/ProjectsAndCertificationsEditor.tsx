import { Plus, Trash2 } from "lucide-react";
import type { CertificationItem, ProjectItem } from "../../types/masterProfile";
import { TagListInput } from "./TagListInput";

interface ProjectsAndCertificationsEditorProps {
  projects: ProjectItem[];
  certifications: CertificationItem[];
  onProjectsChange: (next: ProjectItem[]) => void;
  onCertificationsChange: (next: CertificationItem[]) => void;
}

export function ProjectsAndCertificationsEditor({
  projects,
  certifications,
  onProjectsChange,
  onCertificationsChange,
}: ProjectsAndCertificationsEditorProps) {
  function updateProject(index: number, patch: Partial<ProjectItem>) {
    onProjectsChange(
      projects.map((item, idx) => (idx === index ? { ...item, ...patch } : item)),
    );
  }

  function updateCert(index: number, patch: Partial<CertificationItem>) {
    onCertificationsChange(
      certifications.map((item, idx) => (idx === index ? { ...item, ...patch } : item)),
    );
  }

  return (
    <div className="space-y-8">
      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Projetos Relevantes</h3>
            <p className="text-xs text-slate-600">
              Projetos próprios, acadêmicos, voluntários ou entregas relevantes de portfólio.
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              onProjectsChange([
                ...projects,
                {
                  name: "",
                  role: null,
                  url: null,
                  technologies: [],
                  description: "",
                  highlights: [],
                },
              ])
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Adicionar Projeto</span>
          </button>
        </div>

        {projects.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center text-sm text-slate-500">
            Nenhum projeto cadastrado.
          </div>
        ) : (
          projects.map((proj, idx) => (
            <div
              key={idx}
              className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-xs font-semibold uppercase text-slate-500">
                  Projeto #{idx + 1}
                </span>
                <button
                  type="button"
                  onClick={() => onProjectsChange(projects.filter((_, i) => i !== idx))}
                  className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Remover</span>
                </button>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label htmlFor={`proj-name-${idx}`} className="block text-xs font-medium text-slate-700">Nome *</label>
                  <input
                    id={`proj-name-${idx}`}
                    type="text"
                    required
                    value={proj.name}
                    onChange={(e) => updateProject(idx, { name: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor={`proj-url-${idx}`} className="block text-xs font-medium text-slate-700">Link / Portfólio (opcional)</label>
                  <input
                    id={`proj-url-${idx}`}
                    type="text"
                    value={proj.url ?? ""}
                    onChange={(e) => updateProject(idx, { url: e.target.value || null })}
                    placeholder="https://..."
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div className="md:col-span-2">
                  <label htmlFor={`proj-desc-${idx}`} className="block text-xs font-medium text-slate-700">Descrição</label>
                  <textarea
                    id={`proj-desc-${idx}`}
                    rows={2}
                    value={proj.description}
                    onChange={(e) => updateProject(idx, { description: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
              </div>
              <TagListInput
                label="Ferramentas e competências do projeto"
                placeholder="Ex.: Python, Excel Avançado, Gestão de Projetos"
                values={proj.technologies}
                onChange={(technologies) => updateProject(idx, { technologies })}
              />
            </div>
          ))
        )}
      </section>

      <section className="space-y-4">
        <div className="flex items-center justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Certificações e Cursos</h3>
            <p className="text-xs text-slate-600">
              Certificações, licenças ou cursos concluídos e verificáveis.
            </p>
          </div>
          <button
            type="button"
            onClick={() =>
              onCertificationsChange([
                ...certifications,
                { name: "", issuer: "", issue_date: null, credential_url: null },
              ])
            }
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Adicionar Certificação</span>
          </button>
        </div>

        {certifications.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-5 text-center text-sm text-slate-500">
            Nenhuma certificação cadastrada.
          </div>
        ) : (
          certifications.map((cert, idx) => (
            <div
              key={idx}
              className="space-y-3 rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between border-b border-slate-100 pb-2">
                <span className="text-xs font-semibold uppercase text-slate-500">
                  Certificação #{idx + 1}
                </span>
                <button
                  type="button"
                  onClick={() =>
                    onCertificationsChange(certifications.filter((_, i) => i !== idx))
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:text-red-700"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>Remover</span>
                </button>
              </div>
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <label htmlFor={`cert-name-${idx}`} className="block text-xs font-medium text-slate-700">Nome *</label>
                  <input
                    id={`cert-name-${idx}`}
                    type="text"
                    required
                    value={cert.name}
                    onChange={(e) => updateCert(idx, { name: e.target.value })}
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor={`cert-issuer-${idx}`} className="block text-xs font-medium text-slate-700">Emissor</label>
                  <input
                    id={`cert-issuer-${idx}`}
                    type="text"
                    value={cert.issuer}
                    onChange={(e) => updateCert(idx, { issuer: e.target.value })}
                    placeholder="Ex.: FGV, Coursera, AWS, Conselho Regional"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor={`cert-date-${idx}`} className="block text-xs font-medium text-slate-700">Data</label>
                  <input
                    id={`cert-date-${idx}`}
                    type="text"
                    value={cert.issue_date ?? ""}
                    onChange={(e) => updateCert(idx, { issue_date: e.target.value || null })}
                    placeholder="Ex.: 2024-06"
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
                <div>
                  <label htmlFor={`cert-url-${idx}`} className="block text-xs font-medium text-slate-700">Link da Credencial</label>
                  <input
                    id={`cert-url-${idx}`}
                    type="text"
                    value={cert.credential_url ?? ""}
                    onChange={(e) =>
                      updateCert(idx, { credential_url: e.target.value || null })
                    }
                    placeholder="https://..."
                    className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm focus:border-slate-900 focus:outline-none"
                  />
                </div>
              </div>
            </div>
          ))
        )}
      </section>
    </div>
  );
}
