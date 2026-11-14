import { useState } from "react";
import { ArrowDown, ArrowUp, Lock, Plus, Trash2 } from "lucide-react";
import type { TailoredContent } from "../../types/tailoredResume";

interface TailoredResumeEditorProps {
  content: TailoredContent;
  onChange: (next: TailoredContent) => void;
}

export function TailoredResumeEditor({ content, onChange }: TailoredResumeEditorProps) {
  const [newSkillInput, setNewSkillInput] = useState("");

  function handleAddSkill() {
    const clean = newSkillInput.trim();
    if (!clean) {
      return;
    }
    const alreadyExists = content.highlighted_skills.some(
      (s) => s.toLowerCase() === clean.toLowerCase(),
    );
    if (alreadyExists) {
      setNewSkillInput("");
      return;
    }
    onChange({
      ...content,
      highlighted_skills: [...content.highlighted_skills, clean],
    });
    setNewSkillInput("");
  }

  function handleRemoveSkill(skillToRemove: string) {
    onChange({
      ...content,
      highlighted_skills: content.highlighted_skills.filter((s) => s !== skillToRemove),
    });
  }

  function updateExperienceBullet(expIdx: number, bulletIdx: number, value: string) {
    const nextExperiences = content.experiences.map((exp, idx) => {
      if (idx !== expIdx) {
        return exp;
      }
      const nextBullets = exp.bullets.map((b, bIdx) => (bIdx === bulletIdx ? value : b));
      return { ...exp, bullets: nextBullets };
    });
    onChange({ ...content, experiences: nextExperiences });
  }

  function moveExperienceBullet(expIdx: number, bulletIdx: number, direction: -1 | 1) {
    const exp = content.experiences[expIdx];
    const targetIdx = bulletIdx + direction;
    if (!exp || targetIdx < 0 || targetIdx >= exp.bullets.length) {
      return;
    }
    const nextBullets = [...exp.bullets];
    const [item] = nextBullets.splice(bulletIdx, 1);
    nextBullets.splice(targetIdx, 0, item);

    const nextExperiences = content.experiences.map((entry, idx) =>
      idx === expIdx ? { ...entry, bullets: nextBullets } : entry,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  function addExperienceBullet(expIdx: number) {
    const nextExperiences = content.experiences.map((exp, idx) =>
      idx === expIdx ? { ...exp, bullets: [...exp.bullets, ""] } : exp,
    );
    onChange({ ...content, experiences: nextExperiences });
  }

  function removeExperienceBullet(expIdx: number, bulletIdx: number) {
    const nextExperiences = content.experiences.map((exp, idx) => {
      if (idx !== expIdx) {
        return exp;
      }
      return {
        ...exp,
        bullets: exp.bullets.filter((_, bIdx) => bIdx !== bulletIdx),
      };
    });
    onChange({ ...content, experiences: nextExperiences });
  }

  return (
    <div className="space-y-5">
      <div>
        <label
          htmlFor="editor-headline"
          className="mb-1 block text-xs font-semibold text-slate-800"
        >
          Título / Posicionamento (Headline ATS)
        </label>
        <input
          id="editor-headline"
          type="text"
          maxLength={200}
          value={content.headline}
          onChange={(event) => onChange({ ...content, headline: event.target.value })}
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
        />
      </div>

      <div>
        <label
          htmlFor="editor-summary"
          className="mb-1 block text-xs font-semibold text-slate-800"
        >
          Resumo Profissional Adaptado
        </label>
        <textarea
          id="editor-summary"
          rows={4}
          value={content.summary}
          onChange={(event) => onChange({ ...content, summary: event.target.value })}
          className="w-full rounded-lg border border-slate-300 p-3 text-xs leading-relaxed text-slate-900 focus:border-slate-500 focus:outline-none"
        />
      </div>

      <div>
        <div className="mb-1.5 flex items-center justify-between">
          <span className="text-xs font-semibold text-slate-800">
            Competências em Destaque no Topo
          </span>
          <span className="text-[11px] text-slate-500">
            Mantenha apenas tecnologias reais do seu histórico
          </span>
        </div>
        <div className="mb-2 flex flex-wrap gap-1.5">
          {content.highlighted_skills.map((skill) => (
            <span
              key={skill}
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-800"
            >
              <span>{skill}</span>
              <button
                type="button"
                aria-label={`Remover competência ${skill}`}
                onClick={() => handleRemoveSkill(skill)}
                className="text-slate-500 hover:text-rose-600"
              >
                <Trash2 className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
        <div className="flex gap-2">
          <input
            type="text"
            aria-label="Adicionar tecnologia comprovada"
            value={newSkillInput}
            onChange={(event) => setNewSkillInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                handleAddSkill();
              }
            }}
            placeholder="Adicionar tecnologia comprovada (ex.: PostgreSQL)"
            className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
          />
          <button
            type="button"
            onClick={handleAddSkill}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Adicionar</span>
          </button>
        </div>
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-xs font-semibold text-slate-800">
            Experiências Selecionadas (Reordenar / Ajustar Tópicos)
          </h3>
          <span className="inline-flex items-center gap-1 text-[11px] text-slate-500">
            <Lock className="h-3 w-3" />
            <span>Empresa, cargo e datas bloqueados ao Perfil Mestre</span>
          </span>
        </div>

        {content.experiences.map((exp, expIdx) => {
          const period = `${exp.start_date} — ${exp.is_current ? "Atual" : (exp.end_date ?? "")}`;
          return (
            <div
              key={`${exp.company}-${exp.role}-${exp.start_date}`}
              className="rounded-lg border border-slate-200 bg-slate-50/70 p-3.5"
            >
              <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-2">
                <div>
                  <p className="text-xs font-semibold text-slate-900">{exp.role}</p>
                  <p className="text-[11px] text-slate-600">
                    {exp.company} • {period}
                    {exp.location ? ` • ${exp.location}` : ""}
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => addExperienceBullet(expIdx)}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2 py-1 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                >
                  <Plus className="h-3 w-3" />
                  <span>Novo tópico</span>
                </button>
              </div>

              <div className="space-y-2">
                {exp.bullets.map((bullet, bulletIdx) => (
                  <div key={bulletIdx} className="flex items-start gap-2">
                    <div className="flex flex-col gap-1 pt-1">
                      <button
                        type="button"
                        disabled={bulletIdx === 0}
                        aria-label="Mover tópico para cima"
                        onClick={() => moveExperienceBullet(expIdx, bulletIdx, -1)}
                        className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowUp className="h-3 w-3" />
                      </button>
                      <button
                        type="button"
                        disabled={bulletIdx === exp.bullets.length - 1}
                        aria-label="Mover tópico para baixo"
                        onClick={() => moveExperienceBullet(expIdx, bulletIdx, 1)}
                        className="rounded border border-slate-200 bg-white p-1 text-slate-600 hover:bg-slate-100 disabled:opacity-30"
                      >
                        <ArrowDown className="h-3 w-3" />
                      </button>
                    </div>
                    <textarea
                      rows={2}
                      aria-label={`Tópico ${bulletIdx + 1} de ${exp.role}`}
                      value={bullet}
                      onChange={(event) =>
                        updateExperienceBullet(expIdx, bulletIdx, event.target.value)
                      }
                      className="flex-1 rounded-lg border border-slate-300 bg-white p-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                    <button
                      type="button"
                      aria-label="Remover tópico"
                      onClick={() => removeExperienceBullet(expIdx, bulletIdx)}
                      className="mt-1 rounded border border-slate-200 bg-white p-1.5 text-slate-500 hover:border-rose-200 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
