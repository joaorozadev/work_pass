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
    label: "Linguagens de Programação",
    placeholder: "Ex.: Python, SQL, TypeScript",
  },
  {
    key: "frameworks",
    label: "Frameworks e Bibliotecas",
    placeholder: "Ex.: FastAPI, SQLAlchemy, PySpark, dbt",
  },
  {
    key: "databases",
    label: "Bancos de Dados e Warehouses",
    placeholder: "Ex.: PostgreSQL, BigQuery, Redis",
  },
  {
    key: "devops",
    label: "Cloud, DevOps e Infraestrutura",
    placeholder: "Ex.: Docker, AWS, GitHub Actions, Linux",
  },
  {
    key: "tools",
    label: "Ferramentas e Mensageria",
    placeholder: "Ex.: Git, Airflow, Kafka, Pytest",
  },
  {
    key: "soft_skills",
    label: "Competências Comportamentais",
    placeholder: "Ex.: Comunicação técnica, Mentoria",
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
          Habilidades Técnicas e Idiomas
        </h3>
        <p className="text-xs text-slate-600">
          Essas tags alimentam o cálculo determinístico do Score ATS (0–100%) no Radar de Vagas.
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
