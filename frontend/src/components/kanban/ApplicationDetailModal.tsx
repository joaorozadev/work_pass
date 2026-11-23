import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import {
  AlertCircle,
  CalendarClock,
  CheckCircle2,
  Download,
  ExternalLink,
  FileText,
  History,
  Loader2,
  Mail,
  MessageSquareQuote,
  Save,
  Sparkles,
  Trash2,
  X,
} from "lucide-react";
import { isAbortError } from "../../services/api";
import {
  deleteApplication,
  getApplicationDetail,
  updateApplication,
} from "../../services/applications";
import { getTailoredDownloadUrl } from "../../services/tailor";
import type {
  ApplicationDetailRead,
  ApplicationStatus,
  InterviewPrepRead,
} from "../../types/application";
import type { MasterProfileRead } from "../../types/masterProfile";
import {
  APPLICATION_STATUS_LABELS,
  ORDERED_APPLICATION_STATUSES,
  getStatusLabel,
} from "../../utils/applicationStatus";
import {
  formatDateTimeBRT,
  fromDateTimeLocalBRT,
  toDateTimeLocalBRT,
} from "../../utils/date";
import { isSafeHttpUrl } from "../../utils/url";
import { useEscapeKey } from "../../utils/useEscapeKey";
import { InterviewPrepPanel } from "./InterviewPrepPanel";

type DetailModalTab = "details" | "interview-prep";

interface ApplicationDetailModalProps {
  applicationId: string | null;
  profiles?: MasterProfileRead[];
  onClose: () => void;
  onUpdated: () => void;
  onDeleted: () => void;
  onOpenStudio?: (context: { jobId?: string | null; applicationId?: string }) => void;
}

const SOURCE_LABELS: Record<string, string> = {
  manual: "Movimentação manual",
  radar: "Radar de Vagas",
  studio: "Estúdio de Currículo",
  imap: "IMAP Somente Leitura",
  sistema: "Sistema",
};

export function ApplicationDetailModal({
  applicationId,
  profiles = [],
  onClose,
  onUpdated,
  onDeleted,
  onOpenStudio,
}: ApplicationDetailModalProps) {
  const [detail, setDetail] = useState<ApplicationDetailRead | null>(null);
  const [activeTab, setActiveTab] = useState<DetailModalTab>("details");
  const [isLoading, setIsLoading] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [companyName, setCompanyName] = useState("");
  const [roleTitle, setRoleTitle] = useState("");
  const [status, setStatus] = useState<ApplicationStatus>("SAVED");
  const [masterProfileId, setMasterProfileId] = useState("");
  const [platform, setPlatform] = useState("");
  const [jobUrl, setJobUrl] = useState("");
  const [nextActionLocal, setNextActionLocal] = useState("");
  const [notes, setNotes] = useState("");

  const detailsTabRef = useRef<HTMLButtonElement | null>(null);
  const prepTabRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    setActiveTab("details");
    if (!applicationId) {
      setDetail(null);
      return;
    }
    let active = true;
    const controller = new AbortController();
    setIsLoading(true);
    setError(null);
    setSavedNotice(null);
    setConfirmDelete(false);

    getApplicationDetail(applicationId, controller.signal)
      .then((data) => {
        if (!active || controller.signal.aborted) {
          return;
        }
        setDetail(data);
        setCompanyName(data.company_name);
        setRoleTitle(data.role_title);
        setStatus(data.status);
        setMasterProfileId(data.master_profile_id ?? "");
        setPlatform(data.platform ?? "");
        setJobUrl(data.job_url ?? "");
        setNextActionLocal(toDateTimeLocalBRT(data.next_action_date));
        setNotes(data.notes ?? "");
      })
      .catch((err: unknown) => {
        if (active && !isAbortError(err)) {
          setError(
            err instanceof Error ? err.message : "Erro ao carregar detalhes da candidatura.",
          );
        }
      })
      .finally(() => {
        if (active && !controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [applicationId]);

  useEscapeKey(Boolean(applicationId) && !isSaving && !isDeleting, onClose);

  if (!applicationId) {
    return null;
  }

  function handleTabKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (
      event.key !== "ArrowLeft" &&
      event.key !== "ArrowRight" &&
      event.key !== "Home" &&
      event.key !== "End"
    ) {
      return;
    }
    event.preventDefault();
    if (event.key === "Home") {
      setActiveTab("details");
      detailsTabRef.current?.focus();
      return;
    }
    if (event.key === "End") {
      setActiveTab("interview-prep");
      prepTabRef.current?.focus();
      return;
    }
    const nextTab: DetailModalTab =
      activeTab === "details" ? "interview-prep" : "details";
    setActiveTab(nextTab);
    if (nextTab === "details") {
      detailsTabRef.current?.focus();
    } else {
      prepTabRef.current?.focus();
    }
  }

  function handlePrepUpdated(nextPrep: InterviewPrepRead) {
    setDetail((prev) => (prev ? { ...prev, interview_prep: nextPrep } : prev));
  }

  async function handleSave() {
    if (!detail) {
      return;
    }
    setIsSaving(true);
    setError(null);
    setSavedNotice(null);
    try {
      const updated = await updateApplication(detail.id, {
        company_name: companyName.trim() || detail.company_name,
        role_title: roleTitle.trim() || detail.role_title,
        status,
        master_profile_id: masterProfileId || null,
        platform: platform.trim() || null,
        job_url: jobUrl.trim() || null,
        next_action_date: nextActionLocal ? fromDateTimeLocalBRT(nextActionLocal) : null,
        notes: notes.trim() || null,
      });
      setDetail(updated);
      setMasterProfileId(updated.master_profile_id ?? "");
      setSavedNotice("Alterações salvas no Kanban.");
      onUpdated();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro ao salvar candidatura.");
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDelete() {
    if (!detail) {
      return;
    }
    setIsDeleting(true);
    setError(null);
    try {
      await deleteApplication(detail.id);
      onDeleted();
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Erro ao excluir candidatura.");
    } finally {
      setIsDeleting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="app-detail-title"
    >
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 px-6 py-4">
          <div className="min-w-0">
            <h2 id="app-detail-title" className="truncate text-lg font-semibold text-slate-900">
              {detail ? `${detail.role_title} — ${detail.company_name}` : "Detalhes da Candidatura"}
            </h2>
            {detail && (
              <p className="mt-0.5 text-xs text-slate-500">
                Criada em {formatDateTimeBRT(detail.created_at)}
                {detail.applied_at ? ` • Enviada em ${formatDateTimeBRT(detail.applied_at)}` : ""}
              </p>
            )}
          </div>
          <button
            type="button"
            aria-label="Fechar detalhes"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {detail && !isLoading && (
          <div
            role="tablist"
            aria-label="Seções da candidatura"
            onKeyDown={handleTabKeyDown}
            className="flex items-center gap-1 border-b border-slate-200 bg-slate-50/70 px-6 pt-2"
          >
            <button
              ref={detailsTabRef}
              id="tab-details"
              type="button"
              role="tab"
              aria-selected={activeTab === "details"}
              aria-controls="panel-details"
              tabIndex={activeTab === "details" ? 0 : -1}
              onClick={() => setActiveTab("details")}
              className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-semibold transition ${
                activeTab === "details"
                  ? "border-slate-900 text-slate-900"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <FileText className="h-3.5 w-3.5" />
              <span>Detalhes e Histórico</span>
            </button>

            <button
              ref={prepTabRef}
              id="tab-interview-prep"
              type="button"
              role="tab"
              aria-selected={activeTab === "interview-prep"}
              aria-controls="panel-interview-prep"
              tabIndex={activeTab === "interview-prep" ? 0 : -1}
              onClick={() => setActiveTab("interview-prep")}
              className={`inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-xs font-semibold transition ${
                activeTab === "interview-prep"
                  ? "border-slate-900 text-slate-900"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <MessageSquareQuote className="h-3.5 w-3.5" />
              <span>Preparação para Entrevista</span>
              {detail.interview_prep && (
                <span className="rounded-full bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                  Pronto
                </span>
              )}
            </button>
          </div>
        )}

        <div className="flex-1 space-y-6 overflow-y-auto p-6">
          {error && (
            <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-800">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {savedNotice && (
            <div className="flex items-start gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2.5 text-xs text-emerald-800">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{savedNotice}</span>
            </div>
          )}

          {isLoading || !detail ? (
            <div className="flex items-center justify-center py-16 text-sm text-slate-500">
              <Loader2 className="mr-2 h-5 w-5 animate-spin" />
              <span>Carregando informações da candidatura...</span>
            </div>
          ) : activeTab === "interview-prep" ? (
            <div
              role="tabpanel"
              id="panel-interview-prep"
              aria-labelledby="tab-interview-prep"
            >
              <InterviewPrepPanel
                applicationId={detail.id}
                companyName={detail.company_name}
                roleTitle={detail.role_title}
                linkedProfileId={masterProfileId || detail.master_profile_id || null}
                profiles={profiles}
                initialPrep={detail.interview_prep ?? null}
                onPrepUpdated={handlePrepUpdated}
              />
            </div>
          ) : (
            <div
              role="tabpanel"
              id="panel-details"
              aria-labelledby="tab-details"
              className="space-y-6"
            >
              <section className="space-y-4 rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="app-detail-company" className="mb-1 block text-xs font-medium text-slate-700">
                      Empresa
                    </label>
                    <input
                      id="app-detail-company"
                      type="text"
                      value={companyName}
                      onChange={(e) => setCompanyName(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label htmlFor="app-detail-role" className="mb-1 block text-xs font-medium text-slate-700">
                      Cargo
                    </label>
                    <input
                      id="app-detail-role"
                      type="text"
                      value={roleTitle}
                      onChange={(e) => setRoleTitle(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div>
                    <label htmlFor="app-detail-profile" className="mb-1 block text-xs font-medium text-slate-700">
                      Perfil / Candidato vinculado
                    </label>
                    <select
                      id="app-detail-profile"
                      value={masterProfileId}
                      onChange={(e) => setMasterProfileId(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    >
                      <option value="">Sem perfil vinculado</option>
                      {masterProfileId &&
                        !profiles.some((p) => p.id === masterProfileId) && (
                          <option value={masterProfileId}>
                            {detail.master_profile_name ?? "Perfil vinculado"}
                          </option>
                        )}
                      {profiles.map((profile) => (
                        <option key={profile.id} value={profile.id}>
                          {profile.profile_name}
                          {profile.is_default ? " (Padrão)" : ""}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="app-detail-status" className="mb-1 block text-xs font-medium text-slate-700">
                      Etapa atual
                    </label>
                    <select
                      id="app-detail-status"
                      value={status}
                      onChange={(e) => setStatus(e.target.value as ApplicationStatus)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    >
                      {ORDERED_APPLICATION_STATUSES.map((st) => (
                        <option key={st} value={st}>
                          {APPLICATION_STATUS_LABELS[st]}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label htmlFor="app-detail-platform" className="mb-1 block text-xs font-medium text-slate-700">
                      Portal / Plataforma
                    </label>
                    <input
                      id="app-detail-platform"
                      type="text"
                      value={platform}
                      onChange={(e) => setPlatform(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>

                  <div>
                    <label htmlFor="app-detail-next-action" className="mb-1 block text-xs font-medium text-slate-700">
                      Próxima ação / Prazo (BRT)
                    </label>
                    <input
                      id="app-detail-next-action"
                      type="datetime-local"
                      value={nextActionLocal}
                      onChange={(e) => setNextActionLocal(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label htmlFor="app-detail-url" className="mb-1 block text-xs font-medium text-slate-700">
                    Link da vaga / reunião
                  </label>
                  <div className="flex gap-2">
                    <input
                      id="app-detail-url"
                      type="url"
                      value={jobUrl}
                      onChange={(e) => setJobUrl(e.target.value)}
                      placeholder="https://..."
                      className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                    />
                    {isSafeHttpUrl(jobUrl) && (
                      <a
                        href={jobUrl}
                        target="_blank"
                        rel="noreferrer noopener"
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        <span>Abrir</span>
                      </a>
                    )}
                  </div>
                </div>

                <div>
                  <label htmlFor="app-detail-notes" className="mb-1 block text-xs font-medium text-slate-700">
                    Notas pessoais e acompanhamento
                  </label>
                  <textarea
                    id="app-detail-notes"
                    rows={3}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Registre feedbacks, contatos, links de teste ou observações da vaga..."
                    className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs text-slate-900 focus:border-slate-500 focus:outline-none"
                  />
                </div>
              </section>

              <section className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                    <FileText className="h-4 w-4 text-slate-600" />
                    <span>Currículos Adaptados ({detail.tailored_resumes.length})</span>
                  </h3>
                  {onOpenStudio && (
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        onOpenStudio({
                          jobId: detail.job_posting_id,
                          applicationId: detail.id,
                        });
                      }}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      <span>Abrir no Estúdio de Currículo</span>
                    </button>
                  )}
                </div>

                {detail.tailored_resumes.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-slate-300 p-4 text-xs text-slate-500">
                    Nenhum currículo adaptado foi gerado especificamente para esta candidatura
                    ainda.
                  </p>
                ) : (
                  <div className="space-y-2">
                    {detail.tailored_resumes.map((resume) => (
                      <div
                        key={resume.id}
                        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-3.5"
                      >
                        <div className="space-y-0.5 text-xs">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-slate-900">
                              ATS {resume.ats_score_before}% → {resume.ats_score_after}%
                            </span>
                            <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                              {resume.llm_provider_used}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-500">
                            Gerado em {formatDateTimeBRT(resume.created_at)}
                          </p>
                        </div>

                        <div className="flex items-center gap-2">
                          <a
                            href={getTailoredDownloadUrl(resume.id, "pdf")}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                          >
                            <Download className="h-3.5 w-3.5" />
                            <span>Baixar PDF</span>
                          </a>
                          <a
                            href={getTailoredDownloadUrl(resume.id, "docx")}
                            target="_blank"
                            rel="noreferrer noopener"
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                          >
                            <Download className="h-3.5 w-3.5" />
                            <span>Baixar DOCX</span>
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              <section className="space-y-3">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                  <Mail className="h-4 w-4 text-slate-600" />
                  <span>Timeline de E-mails IMAP ({detail.email_events.length})</span>
                </h3>

                {detail.email_events.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-slate-300 p-4 text-xs text-slate-500">
                    Nenhum retorno de e-mail sincronizado para esta vaga ainda.
                  </p>
                ) : (
                  <div className="space-y-2.5">
                    {detail.email_events.map((ev) => {
                      const interviewLink =
                        typeof ev.extracted_metadata.interview_link === "string"
                          ? ev.extracted_metadata.interview_link
                          : null;
                      const deadline =
                        typeof ev.extracted_metadata.deadline === "string"
                          ? ev.extracted_metadata.deadline
                          : null;
                      const recruiter =
                        typeof ev.extracted_metadata.recruiter_name === "string"
                          ? ev.extracted_metadata.recruiter_name
                          : null;
                      const summary =
                        typeof ev.extracted_metadata.summary === "string"
                          ? ev.extracted_metadata.summary
                          : null;

                      return (
                        <div
                          key={ev.id}
                          className="rounded-xl border border-slate-200 bg-white p-4 text-xs"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <p className="font-semibold text-slate-900">{ev.subject}</p>
                              <p className="mt-0.5 text-[11px] text-slate-500">
                                {ev.sender_name
                                  ? `${ev.sender_name} <${ev.sender_email}>`
                                  : ev.sender_email}{" "}
                                • {formatDateTimeBRT(ev.received_at)}
                              </p>
                            </div>
                            <span className="rounded border border-sky-200 bg-sky-50 px-2 py-0.5 text-[11px] font-medium text-sky-900">
                              {getStatusLabel(ev.detected_status)} (
                              {Math.round(ev.confidence_score * 100)}%)
                            </span>
                          </div>

                          <p className="mt-2 leading-relaxed text-slate-700">
                            {summary ?? ev.snippet}
                          </p>

                          {(interviewLink || deadline || recruiter) && (
                            <div className="mt-2.5 flex flex-wrap items-center gap-3 border-t border-slate-100 pt-2 text-[11px] text-slate-600">
                              {recruiter && <span>Recrutador(a): {recruiter}</span>}
                              {deadline && (
                                <span className="inline-flex items-center gap-1 text-amber-800">
                                  <CalendarClock className="h-3 w-3" />
                                  <span>Prazo: {deadline}</span>
                                </span>
                              )}
                              {isSafeHttpUrl(interviewLink) && interviewLink && (
                                <a
                                  href={interviewLink}
                                  target="_blank"
                                  rel="noreferrer noopener"
                                  className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:underline"
                                >
                                  <ExternalLink className="h-3 w-3" />
                                  <span>Link da Entrevista</span>
                                </a>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                )}
              </section>

              <section className="space-y-3">
                <h3 className="flex items-center gap-1.5 text-sm font-semibold text-slate-900">
                  <History className="h-4 w-4 text-slate-600" />
                  <span>Histórico de Movimentações ({detail.status_history.length})</span>
                </h3>
                <div className="space-y-2">
                  {[...detail.status_history].reverse().map((item, idx) => (
                    <div
                      key={`${item.changed_at}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs"
                    >
                      <div className="space-y-0.5">
                        <p className="font-medium text-slate-900">
                          {item.from_status
                            ? `${getStatusLabel(item.from_status)} → ${getStatusLabel(item.to_status)}`
                            : `Entrada em ${getStatusLabel(item.to_status)}`}
                        </p>
                        {item.note && <p className="text-[11px] text-slate-600">{item.note}</p>}
                      </div>
                      <div className="text-right text-[11px] text-slate-500">
                        <div>{SOURCE_LABELS[item.source] ?? item.source}</div>
                        <div>{formatDateTimeBRT(item.changed_at)}</div>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            </div>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-6 py-4">
          {detail ? (
            confirmDelete ? (
              <div className="flex items-center gap-2">
                <span className="text-xs font-medium text-rose-700">
                  Confirmar exclusão do card?
                </span>
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={handleDelete}
                  className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:opacity-50"
                >
                  {isDeleting ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Trash2 className="h-3.5 w-3.5" />
                  )}
                  <span>Sim, excluir</span>
                </button>
                <button
                  type="button"
                  onClick={() => setConfirmDelete(false)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs text-slate-700 hover:bg-slate-100"
                >
                  Cancelar
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmDelete(true)}
                className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 bg-white px-3 py-2 text-xs font-medium text-rose-700 hover:bg-rose-50"
              >
                <Trash2 className="h-3.5 w-3.5" />
                <span>Excluir Card</span>
              </button>
            )
          ) : (
            <span />
          )}

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 bg-white px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Fechar
            </button>
            <button
              type="button"
              disabled={isSaving || !detail}
              onClick={handleSave}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isSaving ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <Save className="h-3.5 w-3.5" />
              )}
              <span>Salvar Alterações</span>
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
