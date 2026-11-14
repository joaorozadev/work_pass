import { FileCheck2 } from "lucide-react";

interface ResumeAtsPreviewProps {
  htmlPreview: string;
}

export function ResumeAtsPreview({ htmlPreview }: ResumeAtsPreviewProps) {
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-700">
        <span className="inline-flex items-center gap-1.5 font-medium">
          <FileCheck2 className="h-4 w-4 text-emerald-700" />
          <span>Layout ATS-Clean (Coluna única, sem tabelas complexas para Gupy/Workday)</span>
        </span>
        <span className="text-[11px] text-slate-500">Salve edições para atualizar a prévia</span>
      </div>

      <iframe
        title="Prévia do Currículo ATS-Clean"
        srcDoc={htmlPreview}
        sandbox=""
        className="h-[680px] w-full rounded-xl border border-slate-200 bg-white shadow-inner"
      />
    </div>
  );
}
