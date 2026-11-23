import { useMemo } from "react";
import { useDroppable } from "@dnd-kit/core";
import { SortableContext, verticalListSortingStrategy } from "@dnd-kit/sortable";
import type { ApplicationCardRead } from "../../types/application";
import type { KanbanColumnConfig } from "../../utils/applicationStatus";
import { KanbanCard } from "./KanbanCard";

interface KanbanColumnProps {
  column: KanbanColumnConfig;
  cards: ApplicationCardRead[];
  onOpenDetail: (applicationId: string) => void;
  isFiltered?: boolean;
}

export function KanbanColumn({
  column,
  cards,
  onOpenDetail,
  isFiltered = false,
}: KanbanColumnProps) {
  const { setNodeRef, isOver } = useDroppable({
    id: `col:${column.id}`,
    data: {
      type: "column",
      columnId: column.id,
    },
  });

  const cardIds = useMemo(() => cards.map((card) => card.id), [cards]);

  return (
    <div className="flex w-72 shrink-0 flex-col rounded-xl border border-slate-200 bg-slate-50/90">
      <div
        className={`flex items-center justify-between gap-2 rounded-t-xl border-b px-3.5 py-2.5 ${column.headerClasses}`}
      >
        <h3 className="truncate text-xs font-semibold">{column.label}</h3>
        <span className="rounded-full bg-white/80 px-2 py-0.5 text-[11px] font-bold tabular-nums text-slate-800">
          {cards.length}
        </span>
      </div>

      <div
        ref={setNodeRef}
        className={`flex min-h-[420px] flex-1 flex-col gap-2.5 p-2.5 transition ${
          isOver ? "bg-slate-200/60" : ""
        }`}
      >
        <SortableContext
          items={cardIds}
          strategy={verticalListSortingStrategy}
        >
          {cards.length === 0 ? (
            <div className="flex flex-1 items-center justify-center rounded-lg border border-dashed border-slate-300/80 p-4 text-center text-[11px] text-slate-400">
              {isFiltered
                ? "Nenhum card nesta etapa com os filtros ativos"
                : "Arraste um card para esta etapa"}
            </div>
          ) : (
            cards.map((card) => (
              <KanbanCard key={card.id} card={card} onOpenDetail={onOpenDetail} />
            ))
          )}
        </SortableContext>
      </div>
    </div>
  );
}
