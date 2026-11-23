import type { SkillsGroup } from "../../types/masterProfile";
import { TagListInput } from "./TagListInput";

interface SkillsEditorProps {
  skills: SkillsGroup;
  onChange: (next: SkillsGroup) => void;
}

const SKILL_CATEGORIES: {
  key: keyof SkillsGroup;
  label: string;
  placeholder: string;
}[] = [
  {
    key: "languages",
    label: "Linguagens e Especialidades Técnicas",
    placeholder: "Ex.: Python, SQL, Gestão de Projetos, Contabilidade",
  },
  {
    key: "frameworks",
    label: "Frameworks, Metodologias e Normas",
    placeholder: "Ex.: React, FastAPI, Scrum, IFRS / LGPD",
  },
  {
    key: "databases",
    label: "Bancos de Dados e Planilhas",
    placeholder: "Ex.: Excel Avançado, PostgreSQL, Power BI",
  },
  {
    key: "devops",
    label: "Nuvem, Sistemas e Infraestrutura",
    placeholder: "Ex.: Docker, AWS, SAP, ERP",
  },
  {
    key: "tools",
    label: "Ferramentas e Softwares",
    placeholder: "Ex.: Git, Pacote Office, CRM, Trello",
  },
  {
    key: "soft_skills",
    label: "Competências Comportamentais",
    placeholder: "Ex.: Comunicação, Liderança, Resolução de Problemas",
  },
  {
    key: "languages_spoken",
    label: "Idiomas",
    placeholder: "Ex.: Português (Nativo), Inglês (Avançado)",
  },
];

export function SkillsEditor({ skills, onChange }: SkillsEditorProps) {
  return (
    <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
      <div>
        <h3 className="text-sm font-semibold text-slate-900">
          Habilidades, Ferramentas e Idiomas
        </h3>
        <p className="text-xs text-slate-600">
          Essas competências alimentam o cálculo automático de compatibilidade (0–100%) no Radar de
          Vagas.
        </p>
      </div>

      <div className="grid gap-5 md:grid-cols-2">
        {SKILL_CATEGORIES.map((category) => (
          <TagListInput
            key={category.key}
            label={category.label}
            placeholder={category.placeholder}
            values={skills[category.key]}
            onChange={(nextValues) =>
              onChange({ ...skills, [category.key]: nextValues })
            }
          />
        ))}
      </div>
    </div>
  );
}
