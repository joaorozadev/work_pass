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
  Download,
  Kanban,
  List,
  Loader2,
  MailCheck,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { ApplicationDetailModal } from "../components/kanban/ApplicationDetailModal";
import { KanbanCard } from "../components/kanban/KanbanCard";
import { KanbanColumn } from "../components/kanban/KanbanColumn";
import {
  KanbanKpiBar,
  isClosedApplicationStatus,
} from "../components/kanban/KanbanKpiBar";
import { KanbanTableView } from "../components/kanban/KanbanTableView";
import { NewApplicationModal } from "../components/kanban/NewApplicationModal";
import { isAbortError } from "../services/api";
import {
  getApplicationsExportCsvUrl,
  listKanbanApplications,
  moveApplication,
} from "../services/applications";
import { getImapStatus, syncImapEmailsNow } from "../services/emails";
import { listMasterProfiles } from "../services/masterProfiles";
import type {
  ApplicationCardRead,
  ApplicationListFilters,
  ApplicationStatus,
} from "../types/application";
import type { ImapSyncStatusResponse } from "../types/emailTracking";
import type { MasterProfileRead } from "../types/masterProfile";
import { KANBAN_COLUMNS, getColumnForStatus, type KanbanColumnId } from "../utils/applicationStatus";
import { formatDateTimeBRT } from "../utils/date";

export interface KanbanPageProps {
  initialApplicationId?: string | null;
  onOpenStudio?: (context: { jobId?: string | null; applicationId?: string }) => void;
}

const DEFAULT_PLATFORMS: readonly string[] = [
  "LinkedIn",
  "Gupy",
  "Indeed",
  "Glassdoor",
  "Programathor",
  "Vagas.com",
  "Inhire",
  "Direto",
];

function mergePlatformOptions(
  current: string[],
  cards: ApplicationCardRead[],
): string[] {
  const seen = new Set(current.map((item) => item.toLowerCase()));
  const merged = [...current];
  for (const card of cards) {
    const raw = card.platform?.trim();
    if (!raw) {
      continue;
    }
    const key = raw.toLowerCase();
    if (!seen.has(key)) {
      seen.add(key);
      merged.push(raw);
    }
  }
  return merged;
}

export function KanbanPage({
  initialApplicationId = null,
  onOpenStudio,
}: KanbanPageProps = {}) {
  const [cards, setCards] = useState<ApplicationCardRead[]>([]);
  const [profiles, setProfiles] = useState<MasterProfileRead[]>([]);
  const [knownPlatforms, setKnownPlatforms] = useState<string[]>([...DEFAULT_PLATFORMS]);

  const [searchQuery, setSearchQuery] = useState("");
  const [selectedProfileId, setSelectedProfileId] = useState("");
  const [selectedPlatform, setSelectedPlatform] = useState("");
  const [onlyWithDeadline, setOnlyWithDeadline] = useState(false);
  const [onlyWithResume, setOnlyWithResume] = useState(false);
  const [hideEmptyColumns, setHideEmptyColumns] = useState(false);
  const [hideClosedColumns, setHideClosedColumns] = useState(false);
  const [viewMode, setViewMode] = useState<"board" | "list">("board");

  const [imapStatus, setImapStatus] = useState<ImapSyncStatusResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isSyncingEmails, setIsSyncingEmails] = useState(false);
  const [updatingCardIds, setUpdatingCardIds] = useState<Set<string>>(() => new Set());

  const [activeDragId, setActiveDragId] = useState<string | null>(null);
  const preDragCardsRef = useRef<ApplicationCardRead[] | null>(null);

  const [selectedApplicationId, setSelectedApplicationId] = useState<string | null>(
    initialApplicationId ?? null,
  );
  const [isNewModalOpen, setIsNewModalOpen] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const isMountedRef = useRef(true);
  const boardAbortRef = useRef<AbortController | null>(null);
  const boardRequestSeqRef = useRef(0);

  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 6 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  useEffect(() => {
    if (initialApplicationId) {
      setSelectedApplicationId(initialApplicationId);
    }
  }, [initialApplicationId]);

  const apiFilters = useMemo<ApplicationListFilters>(
    () => ({
      search: searchQuery.trim() || undefined,
      master_profile_id: selectedProfileId || null,
      platform: selectedPlatform || undefined,
      has_deadline: onlyWithDeadline ? true : undefined,
      has_resume: onlyWithResume ? true : undefined,
    }),
    [searchQuery, selectedProfileId, selectedPlatform, onlyWithDeadline, onlyWithResume],
  );

  const loadBoard = useCallback(async () => {
    boardAbortRef.current?.abort();
    const controller = new AbortController();
    boardAbortRef.current = controller;
    const requestSeq = ++boardRequestSeqRef.current;

    setIsLoading(true);
    try {
      const [boardResp, statusResp] = await Promise.all([
        listKanbanApplications(apiFilters, controller.signal),
        getImapStatus(controller.signal).catch(() => null),
      ]);
      if (!isMountedRef.current || requestSeq !== boardRequestSeqRef.current) {
        return;
      }
      setCards(boardResp.items);
      setKnownPlatforms((prev) => mergePlatformOptions(prev, boardResp.items));
      if (statusResp) {
        setImapStatus(statusResp);
      }
    } catch (err: unknown) {
      if (isAbortError(err) || !isMountedRef.current || requestSeq !== boardRequestSeqRef.current) {
        return;
      }
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao carregar Painel Kanban.",
      });
    } finally {
      if (isMountedRef.current && requestSeq === boardRequestSeqRef.current) {
        setIsLoading(false);
      }
    }
  }, [apiFilters]);

  useEffect(() => {
    isMountedRef.current = true;
    const profilesController = new AbortController();

    listMasterProfiles(profilesController.signal)
      .then((loadedProfiles) => {
        if (isMountedRef.current && !profilesController.signal.aborted) {
          setProfiles(loadedProfiles);
        }
      })
      .catch((err: unknown) => {
        if (!isAbortError(err) && isMountedRef.current) {
          setProfiles([]);
        }
      });

    return () => {
      isMountedRef.current = false;
      profilesController.abort();
      boardAbortRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadBoard();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadBoard]);

  const visibleCards = useMemo(
    () =>
      hideClosedColumns
        ? cards.filter((card) => !isClosedApplicationStatus(card.status))
        : cards,
    [cards, hideClosedColumns],
  );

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
    for (const card of visibleCards) {
      grouped[getColumnForStatus(card.status)].push(card);
    }
    return grouped;
  }, [visibleCards]);

  const visibleColumns = useMemo(
    () =>
      KANBAN_COLUMNS.filter((column) => {
        if (hideClosedColumns && column.id === "REJECTED") {
          return false;
        }
        if (hideEmptyColumns && cardsByColumn[column.id].length === 0) {
          return false;
        }
        return true;
      }),
    [hideClosedColumns, hideEmptyColumns, cardsByColumn],
  );

  const hasAnyFilter = Boolean(
    searchQuery.trim() ||
      selectedProfileId ||
      selectedPlatform ||
      onlyWithDeadline ||
      onlyWithResume ||
      hideEmptyColumns ||
      hideClosedColumns,
  );

  const activeDragCard = useMemo(
    () => cards.find((c) => c.id === activeDragId) ?? null,
    [cards, activeDragId],
  );

  function resetAllFilters() {
    setSearchQuery("");
    setSelectedProfileId("");
    setSelectedPlatform("");
    setOnlyWithDeadline(false);
    setOnlyWithResume(false);
    setHideEmptyColumns(false);
    setHideClosedColumns(false);
  }

  function resolveTargetColumn(overId: string): KanbanColumnId | null {
    if (overId.startsWith("col:")) {
      const rawColumnId = overId.slice(4);
      const matchedColumn = KANBAN_COLUMNS.find((col) => col.id === rawColumnId);
      return matchedColumn ? matchedColumn.id : null;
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

    const fullColumnCards = cards.filter(
      (c) => getColumnForStatus(c.status) === targetColumn,
    );
    const otherColumnCards = fullColumnCards.filter((c) => c.id !== activeId);

    let targetIndex = otherColumnCards.length;
    if (overId === activeId) {
      const activeIdx = fullColumnCards.findIndex((c) => c.id === activeId);
      if (activeIdx >= 0) {
        targetIndex = activeIdx;
      }
    } else if (!overId.startsWith("col:")) {
      const overIdxInFull = fullColumnCards.findIndex((c) => c.id === overId);
      if (overIdxInFull >= 0) {
        targetIndex = overIdxInFull;
      }
    }

    const originalCard = snapshot?.find((c) => c.id === activeId);
    const originalColumnCards = (snapshot ?? cards).filter(
      (c) => getColumnForStatus(c.status) === targetColumn,
    );
    const originalIndex = originalColumnCards.findIndex((c) => c.id === activeId);

    if (
      originalCard &&
      getColumnForStatus(originalCard.status) === targetColumn &&
      originalIndex === targetIndex
    ) {
      return;
    }

    const activeCard = cards.find((c) => c.id === activeId);
    if (activeCard) {
      const reorderedColumn = [...otherColumnCards];
      reorderedColumn.splice(
        Math.max(0, Math.min(targetIndex, reorderedColumn.length)),
        0,
        activeCard,
      );
      let colCursor = 0;
      setCards((prev) =>
        prev.map((c) =>
          getColumnForStatus(c.status) === targetColumn ? reorderedColumn[colCursor++] : c,
        ),
      );
    }

    try {
      await moveApplication(activeId, {
        status: targetColumn,
        board_position: targetIndex,
      });
      if (isMountedRef.current) {
        await loadBoard();
      }
    } catch (err: unknown) {
      if (!isMountedRef.current) {
        return;
      }
      if (snapshot) {
        setCards(snapshot);
      }
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao mover candidatura no Kanban.",
      });
    }
  }

  async function handleInlineStatusChange(
    applicationId: string,
    nextStatus: ApplicationStatus,
  ) {
    const previousCard = cards.find((c) => c.id === applicationId);
    if (!previousCard || previousCard.status === nextStatus) {
      return;
    }
    setFeedback(null);
    setUpdatingCardIds((prev) => {
      const next = new Set(prev);
      next.add(applicationId);
      return next;
    });
    setCards((prev) =>
      prev.map((c) =>
        c.id === applicationId
          ? { ...c, status: nextStatus, last_status_change_at: new Date().toISOString() }
          : c,
      ),
    );

    try {
      await moveApplication(applicationId, {
        status: nextStatus,
        board_position: 0,
      });
      if (isMountedRef.current) {
        await loadBoard();
      }
    } catch (err: unknown) {
      if (!isMountedRef.current) {
        return;
      }
      setCards((prev) =>
        prev.map((c) => (c.id === applicationId ? previousCard : c)),
      );
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao atualizar etapa da candidatura.",
      });
    } finally {
      if (isMountedRef.current) {
        setUpdatingCardIds((prev) => {
          const next = new Set(prev);
          next.delete(applicationId);
          return next;
        });
      }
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
        text: `E-mail somente leitura sincronizado: ${report.scanned_messages} lido(s), ${report.privacy_filtered_skipped} filtrado(s) localmente, ${report.classified_count} evento(s) de RH, ${report.applications_updated} atualizado(s), ${report.applications_created} novo(s) card(s).`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Erro ao sincronizar e-mails. Verifique suas configurações.",
      });
    } finally {
      setIsSyncingEmails(false);
    }
  }

  return (
    <div className="space-y-4">
      <KanbanKpiBar
        cards={cards}
        isDeadlineFilterActive={onlyWithDeadline}
        onToggleDeadlineFilter={() => setOnlyWithDeadline((prev) => !prev)}
      />

      <div className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-1 flex-wrap items-center gap-2.5">
            <div className="relative min-w-[220px] flex-1 lg:max-w-xs">
              <Search className="pointer-events-none absolute top-2.5 left-3 h-4 w-4 text-slate-400" />
              <input
                type="text"
                aria-label="Filtrar candidaturas por empresa ou cargo"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filtrar por empresa ou cargo..."
                className="w-full rounded-lg border border-slate-300 py-2 pr-3 pl-9 text-xs text-slate-900 placeholder:text-slate-400 focus:border-slate-500 focus:outline-none"
              />
            </div>

            <select
              aria-label="Filtrar por Perfil ou Candidato"
              value={selectedProfileId}
              onChange={(e) => setSelectedProfileId(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-slate-500 focus:outline-none"
            >
              <option value="">Todos os perfis</option>
              {profiles.map((profile) => (
                <option key={profile.id} value={profile.id}>
                  {profile.profile_name}
                  {profile.is_default ? " (Padrão)" : ""}
                </option>
              ))}
            </select>

            <select
              aria-label="Filtrar por Plataforma"
              value={selectedPlatform}
              onChange={(e) => setSelectedPlatform(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-slate-500 focus:outline-none"
            >
              <option value="">Todas as plataformas</option>
              {knownPlatforms.map((platform) => (
                <option key={platform} value={platform}>
                  {platform}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {imapStatus && (
              <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-[11px] text-slate-600">
                <MailCheck className="h-3.5 w-3.5 text-slate-500" />
                <span>
                  {imapStatus.imap_configured
                    ? imapStatus.last_run_at
                      ? `Último e-mail: ${formatDateTimeBRT(imapStatus.last_run_at)}`
                      : "E-mail pronto (somente leitura)"
                    : "E-mail não configurado"}
                </span>
              </span>
            )}

            <button
              type="button"
              disabled={isSyncingEmails}
              onClick={handleSyncEmails}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50 disabled:opacity-50"
            >
              {isSyncingEmails ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <RefreshCw className="h-3.5 w-3.5" />
              )}
              <span>Sincronizar E-mails</span>
            </button>

            <a
              href={getApplicationsExportCsvUrl(apiFilters)}
              download="workpass-candidaturas.csv"
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" />
              <span>Exportar CSV</span>
            </a>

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

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              aria-pressed={onlyWithDeadline}
              onClick={() => setOnlyWithDeadline((prev) => !prev)}
              className={`rounded-full border px-3 py-1 text-[11px] font-medium transition ${
                onlyWithDeadline
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Com prazo
            </button>

            <button
              type="button"
              aria-pressed={onlyWithResume}
              onClick={() => setOnlyWithResume((prev) => !prev)}
              className={`rounded-full border px-3 py-1 text-[11px] font-medium transition ${
                onlyWithResume
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Com CV
            </button>

            {viewMode === "board" && (
              <button
                type="button"
                aria-pressed={hideEmptyColumns}
                onClick={() => setHideEmptyColumns((prev) => !prev)}
                className={`rounded-full border px-3 py-1 text-[11px] font-medium transition ${
                  hideEmptyColumns
                    ? "border-slate-900 bg-slate-900 text-white"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                Ocultar vazias
              </button>
            )}

            <button
              type="button"
              aria-pressed={hideClosedColumns}
              onClick={() => setHideClosedColumns((prev) => !prev)}
              className={`rounded-full border px-3 py-1 text-[11px] font-medium transition ${
                hideClosedColumns
                  ? "border-slate-900 bg-slate-900 text-white"
                  : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              Ocultar encerradas
            </button>

            {hasAnyFilter && (
              <button
                type="button"
                onClick={resetAllFilters}
                className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-[11px] font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Limpar filtros</span>
              </button>
            )}
          </div>

          <div
            role="group"
            aria-label="Modo de visualização"
            className="inline-flex rounded-lg border border-slate-300 bg-slate-50 p-0.5"
          >
            <button
              type="button"
              aria-pressed={viewMode === "board"}
              onClick={() => setViewMode("board")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition ${
                viewMode === "board"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Kanban className="h-3.5 w-3.5" />
              <span>Quadro</span>
            </button>
            <button
              type="button"
              aria-pressed={viewMode === "list"}
              onClick={() => setViewMode("list")}
              className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-medium transition ${
                viewMode === "list"
                  ? "bg-white text-slate-900 shadow-xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <List className="h-3.5 w-3.5" />
              <span>Lista</span>
            </button>
          </div>
        </div>
      </div>

      <FeedbackBanner feedback={feedback} />

      {isLoading ? (
        <div className="flex items-center justify-center rounded-xl border border-slate-200 bg-white py-20 text-sm text-slate-600">
          <Loader2 className="mr-2 h-5 w-5 animate-spin text-slate-500" />
          <span>Carregando funil de candidaturas...</span>
        </div>
      ) : viewMode === "list" ? (
        <KanbanTableView
          cards={visibleCards}
          updatingCardIds={updatingCardIds}
          onOpenDetail={setSelectedApplicationId}
          onChangeStatus={handleInlineStatusChange}
        />
      ) : visibleColumns.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-12 text-center">
          <p className="text-sm font-medium text-slate-700">
            Nenhuma coluna visível com os filtros selecionados.
          </p>
          <button
            type="button"
            onClick={resetAllFilters}
            className="mt-3 inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-medium text-slate-800 hover:bg-slate-50"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>Limpar filtros</span>
          </button>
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
            {visibleColumns.map((column) => (
              <KanbanColumn
                key={column.id}
                column={column}
                cards={cardsByColumn[column.id]}
                onOpenDetail={setSelectedApplicationId}
                isFiltered={hasAnyFilter}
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
        profiles={profiles}
        defaultProfileId={selectedProfileId || null}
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
        profiles={profiles}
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
