import { useId, useState, type KeyboardEvent } from "react";
import { Plus, X } from "lucide-react";

interface TagListInputProps {
  label: string;
  placeholder: string;
  values: string[];
  onChange: (nextValues: string[]) => void;
}

export function TagListInput({
  label,
  placeholder,
  values,
  onChange,
}: TagListInputProps) {
  const [draft, setDraft] = useState("");
  const inputId = useId();

  function commitTags(rawInput: string) {
    const parts = rawInput
      .split(",")
      .map((part) => part.trim())
      .filter(Boolean);

    if (parts.length === 0) {
      return;
    }

    const existingLower = new Set(values.map((item) => item.toLowerCase()));
    const appended: string[] = [];
    for (const part of parts) {
      if (!existingLower.has(part.toLowerCase())) {
        existingLower.add(part.toLowerCase());
        appended.push(part);
      }
    }

    if (appended.length > 0) {
      onChange([...values, ...appended]);
    }
    setDraft("");
  }

  function handleKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      commitTags(draft);
    }
  }

  function removeTag(indexToRemove: number) {
    onChange(values.filter((_, idx) => idx !== indexToRemove));
  }

  return (
    <div>
      <label htmlFor={inputId} className="block text-xs font-medium text-slate-700">{label}</label>
      <div className="mt-1.5 flex gap-2">
        <input
          id={inputId}
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-900 focus:outline-none"
        />
        <button
          type="button"
          onClick={() => commitTags(draft)}
          className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>Adicionar</span>
        </button>
      </div>
      {values.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1.5">
          {values.map((item, idx) => (
            <span
              key={`${item}-${idx}`}
              className="inline-flex items-center gap-1 rounded-md bg-slate-100 px-2 py-1 text-xs font-medium text-slate-800"
            >
              <span>{item}</span>
              <button
                type="button"
                aria-label={`Remover ${item}`}
                onClick={() => removeTag(idx)}
                className="rounded text-slate-500 hover:text-slate-900"
              >
                <X className="h-3 w-3" />
              </button>
            </span>
          ))}
        </div>
      )}
    </div>
  );
}
