import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  DndContext,
  DragOverlay,
  KeyboardSensor,
  PointerSensor,
  closestCorners,
  useSensor,
  useSensors,
  type DragEndEvent,
  type DragOverEvent,
  type DragStartEvent,
} from "@dnd-kit/core";
import { sortableKeyboardCoordinates } from "@dnd-kit/sortable";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  MailCheck,
  Plus,
  RefreshCw,
  Search,
} from "lucide-react";
import { ApplicationDetailModal } from "../components/kanban/ApplicationDetailModal";
import { KanbanCard } from "../components/kanban/KanbanCard";
import { KanbanColumn } from "../components/kanban/KanbanColumn";
import { NewApplicationModal } from "../components/kanban/NewApplicationModal";
import { listKanbanApplications, moveApplication } from "../services/applications";
import { getImapStatus, syncImapEmailsNow } from "../services/emails";
import type { ApplicationCardRead } from "../types/application";
import type { ImapSyncStatusResponse } from "../types/emailTracking";
import { KANBAN_COLUMNS, getColumnForStatus, type KanbanColumnId } from "../utils/applicationStatus";
import { formatDateTimeBRT } from "../utils/date";

interface KanbanPageProps {
  onOpenStudio?: (context: { jobId?: string | null; applicationId?: string }) => void;
}

export function KanbanPage({ onOpenStudio }: KanbanPageProps = {}) {
  const [cards, setCards] = useState<ApplicationCardRead[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [imapStatus, setImapStatus] = useState<ImapSyncStatusResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSyncingEmails, setIsSyncingEmails] = useState(false);

  const [activeDragId, setActiveDragId] = useState<string | null>(null);
  const preDragCardsRef = useRef<ApplicationCardRead[] | null>(null);

  const [selectedApplicationId, setSelectedApplicationId] = useState<string | null>(null);
  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [feedback, setFeedback] = useState<{
    kind: "success" | "error";
    text: string;
  } | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const loadBoard = useCallback(async () => {
    setIsLoading(true);
    try {
      const [boardResp, statusResp] = await Promise.all([
        listKanbanApplications({ search: searchQuery }),
        getImapStatus().catch(() => null),
      ]);
      setCards(boardResp.items);
      if (statusResp) {
        setImapStatus(statusResp);
      }
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao carregar Painel Kanban.",
      });
    } finally {
      setIsLoading(false);
    }
  }, [searchQuery]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadBoard();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadBoard]);

  const cardsByColumn = useMemo(() => {
    const grouped: Record<KanbanColumnId, ApplicationCardRead[]> = {
      SAVED: [],
      TAILORING: [],
      APPLIED: [],
      SCREENING: [],
      TECHNICAL_TEST: [],
      INTERVIEW: [],
      OFFER: [],
      REJECTED: [],
    };
    for (const card of cards) {
      grouped[getColumnForStatus(card.status)].push(card);
    }
    return grouped;
  }, [cards]);

  const activeDragCard = useMemo(
    () => cards.find((c) => c.id === activeDragId) ?? null,
    [cards, activeDragId],
  );

  function resolveTargetColumn(overId: string): KanbanColumnId | null {
    if (overId.startsWith("col:")) {
      return overId.replace("col:", "") as KanbanColumnId;
    }
    const overCard = cards.find((c) => c.id === overId);
    return overCard ? getColumnForStatus(overCard.status) : null;
  }

  function handleDragStart(event: DragStartEvent) {
    preDragCardsRef.current = cards;
    setActiveDragId(String(event.active.id));
    setFeedback(null);
  }

  function handleDragOver(event: DragOverEvent) {
    const { active, over } = event;
    if (!over) {
      return;
    }
    const activeId = String(active.id);
    const overId = String(over.id);
    if (activeId === overId) {
      return;
    }

    const activeCard = cards.find((c) => c.id === activeId);
    if (!activeCard) {
      return;
    }
    const activeColumn = getColumnForStatus(activeCard.status);
    const targetColumn = resolveTargetColumn(overId);
    if (!targetColumn || activeColumn === targetColumn) {
      return;
    }

    setCards((prev) =>
      prev.map((c) => (c.id === activeId ? { ...c, status: targetColumn } : c)),
    );
  }

  async function handleDragEnd(event: DragEndEvent) {
    const { active, over } = event;
    const snapshot = preDragCardsRef.current;
    preDragCardsRef.current = null;
    setActiveDragId(null);

    if (!over) {
      if (snapshot) {
        setCards(snapshot);
      }
      return;
    }

    const activeId = String(active.id);
    const overId = String(over.id);
    const targetColumn = resolveTargetColumn(overId);
    if (!targetColumn) {
      if (snapshot) {
        setCards(snapshot);
      }
      return;
    }

    const columnCards = cards
      .filter((c) => getColumnForStatus(c.status) === targetColumn && c.id !== activeId);
    let targetIndex = columnCards.length;
    if (!overId.startsWith("col:")) {
      const overIdx = columnCards.findIndex((c) => c.id === overId);
      if (overIdx >= 0) {
        targetIndex = overIdx;
      }
    }

    const originalCard = snapshot?.find((c) => c.id === activeId);
    if (
      originalCard &&
      getColumnForStatus(originalCard.status) === targetColumn &&
      originalCard.board_position === targetIndex
    ) {
      return;
    }

    try {
      await moveApplication(activeId, {
        status: targetColumn,
        board_position: targetIndex,
      });
      await loadBoard();
    } catch (err: unknown) {
      if (snapshot) {
        setCards(snapshot);
      }
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao mover candidatura no Kanban.",
      });
    }
  }

  async function handleSyncEmails() {
    setIsSyncingEmails(true);
    setFeedback(null);
    try {
      const report = await syncImapEmailsNow();
      await loadBoard();
      setFeedback({
        kind: "success",
        text: `IMAP readonly sincronizado: ${report.scanned_messages} lido(s), ${report.privacy_filtered_skipped} filtrado(s) localmente, ${report.classified_count} evento(s) de RH, ${report.applications_updated} atualizado(s), ${report.applications_created} novo(s) card(s).`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao sincronizar e-mails IMAP. Verifique suas configurações.",
      });
    } finally {
      setIsSyncingEmails(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs lg:flex-row lg:items-center lg:justify-between">
        <div className="relative flex-1 lg:max-w-sm">
          <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Filtrar por empresa ou cargo..."
            className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
          />
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {imapStatus && (
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600">
              <MailCheck className="h-3.5 w-3.5 text-slate-500" />
              <span>
                {imapStatus.imap_configured
                  ? imapStatus.last_run_at
                    ? `Último IMAP: ${formatDateTimeBRT(imapStatus.last_run_at)}`
                    : "IMAP pronto (somente leitura)"
                  : "IMAP não configurado"}
              </span>
            </span>
          )}

          <button
            type="button"
            disabled={isSyncingEmails}
            onClick={handleSyncEmails}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
          >
            {isSyncingEmails ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" />
            )}
            <span>Sincronizar E-mails (IMAP)</span>
          </button>

          <button
            type="button"
            onClick={() => setIsNewModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Nova Candidatura</span>
          </button>
        </div>
      </div>

      {feedback && (
        <div
          className={`flex items-start gap-2 rounded-xl border px-4 py-3 text-xs ${
            feedback.kind === "success"
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-rose-200 bg-rose-50 text-rose-900"
          }`}
        >
          {feedback.kind === "success" ? (
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700" />
          ) : (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-700" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {isLoading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-slate-500" />
          <span>Carregando funil Kanban...</span>
        </div>
      ) : (
        <DndContext
          sensors={sensors}
          collisionDetection={closestCorners}
          onDragStart={handleDragStart}
          onDragOver={handleDragOver}
          onDragEnd={handleDragEnd}
          onDragCancel={() => {
            if (preDragCardsRef.current) {
              setCards(preDragCardsRef.current);
              preDragCardsRef.current = null;
            }
            setActiveDragId(null);
          }}
        >
          <div className="flex gap-4 overflow-x-auto pb-4">
            {KANBAN_COLUMNS.map((column) => (
              <KanbanColumn
                key={column.id}
                column={column}
                cards={cardsByColumn[column.id]}
                onOpenDetail={setSelectedApplicationId}
              />
            ))}
          </div>

          <DragOverlay>
            {activeDragCard ? (
              <div className="w-72">
                <KanbanCard
                  card={activeDragCard}
                  onOpenDetail={() => undefined}
                  isOverlay
                />
              </div>
            ) : null}
          </DragOverlay>
        </DndContext>
      )}

      <NewApplicationModal
        isOpen={isNewModalOpen}
        onClose={() => setIsNewModalOpen(false)}
        onCreated={() => {
          setFeedback({
            kind: "success",
            text: "Nova candidatura adicionada ao Painel Kanban.",
          });
          void loadBoard();
        }}
      />

      <ApplicationDetailModal
        applicationId={selectedApplicationId}
        onClose={() => setSelectedApplicationId(null)}
        onUpdated={() => void loadBoard()}
        onDeleted={() => {
          setFeedback({
            kind: "success",
            text: "Candidatura removida do Kanban.",
          });
          void loadBoard();
        }}
        onOpenStudio={onOpenStudio}
      />
    </div>
  );
}
