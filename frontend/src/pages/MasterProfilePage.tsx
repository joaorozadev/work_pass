import { useEffect, useState, type FormEvent } from "react";
import {
  Award,
  Briefcase,
  Clock,
  GraduationCap,
  Loader2,
  Save,
  User,
  Wrench,
} from "lucide-react";
import { FeedbackBanner, type FeedbackMessage } from "../components/common/FeedbackBanner";
import { EducationEditor } from "../components/master-profile/EducationEditor";
import { ExperienceEditor } from "../components/master-profile/ExperienceEditor";
import { ProfileSelectorBar } from "../components/master-profile/ProfileSelectorBar";
import { ProjectsAndCertificationsEditor } from "../components/master-profile/ProjectsAndCertificationsEditor";
import { ResumeImportModal } from "../components/master-profile/ResumeImportModal";
import { SkillsEditor } from "../components/master-profile/SkillsEditor";
import { isAbortError } from "../services/api";
import {
  createMasterProfile,
  deleteMasterProfile,
  exportMasterProfilesJson,
  importMasterProfilesJson,
  listMasterProfiles,
  replaceMasterProfile,
  setDefaultMasterProfile,
} from "../services/masterProfiles";
import {
  createEmptyMasterProfilePayload,
  type MasterProfileBackupBundle,
  type MasterProfileImportPreview,
  type MasterProfilePayload,
  type MasterProfileRead,
} from "../types/masterProfile";
import { formatDateTimeBRT } from "../utils/date";

type EditorTab = "basic" | "experiences" | "education" | "skills" | "projects";

function toPayload(profile: MasterProfileRead): MasterProfilePayload {
  return {
    profile_name: profile.profile_name,
    target_role: profile.target_role,
    is_default: profile.is_default,
    full_name: profile.full_name,
    email: profile.email,
    phone: profile.phone,
    location: profile.location,
    linkedin_url: profile.linkedin_url,
    github_url: profile.github_url,
    portfolio_url: profile.portfolio_url,
    base_summary: profile.base_summary,
    experiences: profile.experiences,
    education: profile.education,
    skills: profile.skills,
    projects: profile.projects,
    certifications: profile.certifications,
  };
}

export function MasterProfilePage() {
  const [profiles, setProfiles] = useState<MasterProfileRead[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isNewDraft, setIsNewDraft] = useState(false);
  const [formState, setFormState] = useState<MasterProfilePayload>(() =>
    createEmptyMasterProfilePayload(""),
  );
  const [activeTab, setActiveTab] = useState<EditorTab>("basic");
  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(false);
  const [isImportOpen, setIsImportOpen] = useState(false);
  const [feedback, setFeedback] = useState<FeedbackMessage | null>(null);

  const selectedProfile =
    !isNewDraft && selectedId
      ? profiles.find((item) => item.id === selectedId) ?? null
      : null;

  useEffect(() => {
    let active = true;
    const controller = new AbortController();
    listMasterProfiles(controller.signal)
      .then((loaded) => {
        if (!active || controller.signal.aborted) {
          return;
        }
        setProfiles(loaded);
        if (loaded.length > 0) {
          const preferred = loaded.find((item) => item.is_default) ?? loaded[0];
          setSelectedId(preferred.id);
          setIsNewDraft(false);
          setFormState(toPayload(preferred));
        } else {
          setSelectedId(null);
          setIsNewDraft(true);
          setFormState(createEmptyMasterProfilePayload(""));
        }
      })
      .catch((err: unknown) => {
        if (active && !isAbortError(err)) {
          setFeedback({
            kind: "error",
            text:
              err instanceof Error
                ? err.message
                : "Não foi possível carregar os Perfis Mestres.",
          });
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
  }, []);

  function updateForm(patch: Partial<MasterProfilePayload>) {
    setFormState((prev) => ({ ...prev, ...patch }));
    setHasUnsavedChanges(true);
    setFeedback(null);
  }

  function handleSelectProfile(profile: MasterProfileRead) {
    setSelectedId(profile.id);
    setIsNewDraft(false);
    setFormState(toPayload(profile));
    setHasUnsavedChanges(false);
    setFeedback(null);
  }

  function handleStartNewProfile() {
    setSelectedId(null);
    setIsNewDraft(true);
    setFormState({
      ...createEmptyMasterProfilePayload(""),
      is_default: profiles.length === 0,
    });
    setActiveTab("basic");
    setHasUnsavedChanges(true);
    setFeedback(null);
  }

  function handleApplyImportDraft(preview: MasterProfileImportPreview) {
    setSelectedId(null);
    setIsNewDraft(true);
    setFormState({
      ...preview.profile_draft,
      is_default: profiles.length === 0,
    });
    setActiveTab("basic");
    setHasUnsavedChanges(true);
    setFeedback({
      kind: "success",
      text: "Rascunho carregado do currículo. Revise os campos e clique em Salvar Perfil Mestre.",
    });
  }

  function validateBeforeSubmit(): string | null {
    if (
      !formState.profile_name.trim() ||
      !formState.full_name.trim() ||
      !formState.email.trim() ||
      !formState.phone.trim() ||
      !formState.location.trim()
    ) {
      setActiveTab("basic");
      return "Preencha os campos obrigatórios: Nome do perfil, Nome completo, E-mail, Telefone e Localização.";
    }

    for (let i = 0; i < formState.experiences.length; i += 1) {
      const exp = formState.experiences[i];
      if (!exp.role.trim() || !exp.company.trim() || !exp.start_date.trim()) {
        setActiveTab("experiences");
        return `Experiência #${i + 1}: preencha Cargo, Empresa e Data de Início.`;
      }
    }

    for (let i = 0; i < formState.education.length; i += 1) {
      const edu = formState.education[i];
      if (!edu.institution.trim() || !edu.degree.trim()) {
        setActiveTab("education");
        return `Formação #${i + 1}: preencha Instituição e Grau.`;
      }
    }

    for (let i = 0; i < formState.projects.length; i += 1) {
      if (!formState.projects[i].name.trim()) {
        setActiveTab("projects");
        return `Projeto #${i + 1}: informe o Nome do projeto.`;
      }
    }

    for (let i = 0; i < formState.certifications.length; i += 1) {
      if (!formState.certifications[i].name.trim()) {
        setActiveTab("projects");
        return `Certificação #${i + 1}: informe o Nome da certificação.`;
      }
    }

    return null;
  }

  async function handleSave(event: FormEvent) {
    event.preventDefault();
    const validationError = validateBeforeSubmit();
    if (validationError) {
      setFeedback({ kind: "error", text: validationError });
      return;
    }

    setIsSaving(true);
    setFeedback(null);
    try {
      const saved = isNewDraft || !selectedId
        ? await createMasterProfile(formState)
        : await replaceMasterProfile(selectedId, formState);

      const refreshed = await listMasterProfiles();
      setProfiles(refreshed);
      setSelectedId(saved.id);
      setIsNewDraft(false);
      setFormState(toPayload(saved));
      setHasUnsavedChanges(false);
      setFeedback({
        kind: "success",
        text: `Perfil Mestre "${saved.profile_name}" salvo com sucesso.`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Falha ao salvar o Perfil Mestre.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function handleSetDefault(profileId: string) {
    setIsSaving(true);
    setFeedback(null);
    try {
      const updated = await setDefaultMasterProfile(profileId);
      const refreshed = await listMasterProfiles();
      setProfiles(refreshed);
      if (!isNewDraft && selectedId) {
        if (selectedId === updated.id) {
          if (hasUnsavedChanges) {
            setFormState((prev) => ({ ...prev, is_default: true }));
          } else {
            setFormState(toPayload(updated));
          }
        } else {
          setFormState((prev) => ({ ...prev, is_default: false }));
        }
      } else if (!hasUnsavedChanges) {
        setSelectedId(updated.id);
        setIsNewDraft(false);
        setFormState(toPayload(updated));
      }
      setFeedback({
        kind: "success",
        text: `"${updated.profile_name}" agora é o perfil padrão.`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao definir perfil padrão.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function handleDelete(profileId: string) {
    setIsSaving(true);
    setFeedback(null);
    try {
      await deleteMasterProfile(profileId);
      const refreshed = await listMasterProfiles();
      setProfiles(refreshed);
      if (refreshed.length > 0) {
        const next = refreshed.find((item) => item.is_default) ?? refreshed[0];
        setSelectedId(next.id);
        setIsNewDraft(false);
        setFormState(toPayload(next));
      } else {
        setSelectedId(null);
        setIsNewDraft(true);
        setFormState(createEmptyMasterProfilePayload(""));
      }
      setHasUnsavedChanges(false);
      setFeedback({ kind: "success", text: "Perfil Mestre excluído." });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text: err instanceof Error ? err.message : "Erro ao excluir o Perfil Mestre.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function handleExportBackupJson() {
    setIsSaving(true);
    setFeedback(null);
    try {
      const bundle = await exportMasterProfilesJson();
      const serialized = JSON.stringify(bundle, null, 2);
      const blob = new Blob([serialized], { type: "application/json;charset=utf-8" });
      const downloadUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = downloadUrl;
      anchor.download = "workpass-perfis-backup.json";
      document.body.appendChild(anchor);
      anchor.click();
      document.body.removeChild(anchor);
      URL.revokeObjectURL(downloadUrl);
      setFeedback({
        kind: "success",
        text: `Backup exportado com ${bundle.profiles.length} perfil(is) no arquivo workpass-perfis-backup.json.`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Não foi possível exportar o backup dos perfis.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  async function handleImportBackupJson(file: File) {
    if (!file.name.toLowerCase().endsWith(".json")) {
      setFeedback({
        kind: "error",
        text: "Selecione um arquivo com extensão .json exportado pelo WorkPass.",
      });
      return;
    }

    setIsSaving(true);
    setFeedback(null);
    try {
      const rawText = await file.text();
      let parsed: unknown;
      try {
        parsed = JSON.parse(rawText);
      } catch {
        throw new Error("O arquivo selecionado não contém um JSON válido.");
      }

      if (
        !parsed ||
        typeof parsed !== "object" ||
        !Array.isArray((parsed as { profiles?: unknown }).profiles)
      ) {
        throw new Error(
          "Formato de backup inválido. Selecione um arquivo JSON gerado pelo WorkPass.",
        );
      }

      const rawBundle = parsed as {
        schema_version?: unknown;
        exported_at?: unknown;
        profiles: MasterProfilePayload[];
      };

      if (rawBundle.schema_version !== undefined && rawBundle.schema_version !== 1) {
        throw new Error(
          "Versão de backup não suportada. Use um arquivo compatível com a versão 1.",
        );
      }

      if (rawBundle.profiles.length === 0) {
        throw new Error("O arquivo JSON selecionado não contém nenhum perfil para importar.");
      }

      const bundle: MasterProfileBackupBundle = {
        schema_version: 1,
        exported_at:
          typeof rawBundle.exported_at === "string" && rawBundle.exported_at.trim()
            ? rawBundle.exported_at
            : new Date().toISOString(),
        profiles: rawBundle.profiles,
      };

      const result = await importMasterProfilesJson(bundle);
      const refreshed = await listMasterProfiles();
      setProfiles(refreshed);

      const firstImported = result.profiles[0] ?? refreshed[0] ?? null;
      if (firstImported) {
        setSelectedId(firstImported.id);
        setIsNewDraft(false);
        setFormState(toPayload(firstImported));
        setHasUnsavedChanges(false);
      }

      const renamedNote =
        result.renamed_profiles.length > 0
          ? ` Nomes ajustados para evitar duplicidade: ${result.renamed_profiles.join(", ")}.`
          : "";
      setFeedback({
        kind: "success",
        text: `Backup restaurado: ${result.imported_count} perfil(is) importado(s) com sucesso.${renamedNote}`,
      });
    } catch (err: unknown) {
      setFeedback({
        kind: "error",
        text:
          err instanceof Error
            ? err.message
            : "Não foi possível importar o arquivo JSON selecionado.",
      });
    } finally {
      setIsSaving(false);
    }
  }

  const totalSkillsCount =
    formState.skills.languages.length +
    formState.skills.frameworks.length +
    formState.skills.databases.length +
    formState.skills.devops.length +
    formState.skills.tools.length +
    formState.skills.soft_skills.length +
    formState.skills.languages_spoken.length;

  const tabs: { id: EditorTab; label: string; count?: number; icon: typeof User }[] = [
    { id: "basic", label: "Dados Básicos e Resumo", icon: User },
    {
      id: "experiences",
      label: "Experiências",
      count: formState.experiences.length,
      icon: Briefcase,
    },
    {
      id: "education",
      label: "Formação",
      count: formState.education.length,
      icon: GraduationCap,
    },
    { id: "skills", label: "Habilidades", count: totalSkillsCount, icon: Wrench },
    {
      id: "projects",
      label: "Projetos e Certificações",
      count: formState.projects.length + formState.certifications.length,
      icon: Award,
    },
  ];

  if (isLoading) {
    return (
      <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-8 text-sm text-slate-600">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Carregando Perfis Mestres...</span>
      </div>
    );
  }

  return (
    <div>
      <ProfileSelectorBar
        profiles={profiles}
        selectedProfileId={selectedId}
        isNewDraft={isNewDraft}
        isBusy={isSaving}
        onSelectProfile={handleSelectProfile}
        onStartNewProfile={handleStartNewProfile}
        onOpenImportModal={() => setIsImportOpen(true)}
        onExportBackupJson={() => void handleExportBackupJson()}
        onImportBackupJson={(file) => void handleImportBackupJson(file)}
        onSetDefault={handleSetDefault}
        onDeleteProfile={handleDelete}
      />

      <FeedbackBanner feedback={feedback} className="mb-5" />

      <form onSubmit={handleSave} noValidate className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Seções do Perfil Mestre">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "bg-slate-900 text-white"
                      : "bg-white text-slate-700 border border-slate-200 hover:bg-slate-100"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{tab.label}</span>
                  {typeof tab.count === "number" && (
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] ${
                        active ? "bg-slate-700 text-slate-100" : "bg-slate-100 text-slate-600"
                      }`}
                    >
                      {tab.count}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-3">
            {selectedProfile && (
              <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                <Clock className="h-3.5 w-3.5" />
                <span>Atualizado em {formatDateTimeBRT(selectedProfile.updated_at)}</span>
              </span>
            )}
            {hasUnsavedChanges && (
              <span className="rounded-md bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                Alterações não salvas
              </span>
            )}
            <button
              type="submit"
              disabled={isSaving}
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {isSaving ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Save className="h-4 w-4" />
              )}
              <span>{isSaving ? "Salvando..." : "Salvar Perfil Mestre"}</span>
            </button>
          </div>
        </div>

        {activeTab === "basic" && (
          <div className="space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
            <div className="grid gap-4 md:grid-cols-3">
              <div>
                <label htmlFor="mp-profile-name" className="block text-xs font-medium text-slate-700">
                  Nome do perfil *
                </label>
                <input
                  id="mp-profile-name"
                  type="text"
                  value={formState.profile_name}
                  onChange={(e) => updateForm({ profile_name: e.target.value })}
                  placeholder="Ex.: João - Desenvolvedor ou Maria - Financeiro"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-target-role" className="block text-xs font-medium text-slate-700">
                  Cargo alvo principal
                </label>
                <input
                  id="mp-target-role"
                  type="text"
                  value={formState.target_role ?? ""}
                  onChange={(e) => updateForm({ target_role: e.target.value || null })}
                  placeholder="Ex.: Desenvolvedor Júnior, Analista Administrativo, Enfermeiro(a)"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div className="flex items-end pb-2">
                <label className="inline-flex items-center gap-2 text-sm font-medium text-slate-700">
                  <input
                    type="checkbox"
                    checked={formState.is_default}
                    onChange={(e) => updateForm({ is_default: e.target.checked })}
                    className="rounded border-slate-300"
                  />
                  <span>Definir como perfil padrão</span>
                </label>
              </div>
            </div>

            <div className="grid gap-4 border-t border-slate-100 pt-5 md:grid-cols-2">
              <div>
                <label htmlFor="mp-full-name" className="block text-xs font-medium text-slate-700">
                  Nome completo *
                </label>
                <input
                  id="mp-full-name"
                  type="text"
                  value={formState.full_name}
                  onChange={(e) => updateForm({ full_name: e.target.value })}
                  placeholder="Seu nome completo"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-email" className="block text-xs font-medium text-slate-700">E-mail *</label>
                <input
                  id="mp-email"
                  type="email"
                  value={formState.email}
                  onChange={(e) => updateForm({ email: e.target.value })}
                  placeholder="voce@exemplo.com"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-phone" className="block text-xs font-medium text-slate-700">Telefone *</label>
                <input
                  id="mp-phone"
                  type="text"
                  value={formState.phone}
                  onChange={(e) => updateForm({ phone: e.target.value })}
                  placeholder="(11) 99999-9999"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-location" className="block text-xs font-medium text-slate-700">Localização *</label>
                <input
                  id="mp-location"
                  type="text"
                  value={formState.location}
                  onChange={(e) => updateForm({ location: e.target.value })}
                  placeholder="Ex.: São Paulo, SP"
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-linkedin" className="block text-xs font-medium text-slate-700">LinkedIn</label>
                <input
                  id="mp-linkedin"
                  type="text"
                  value={formState.linkedin_url ?? ""}
                  onChange={(e) => updateForm({ linkedin_url: e.target.value || null })}
                  placeholder="https://linkedin.com/in/..."
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div>
                <label htmlFor="mp-github" className="block text-xs font-medium text-slate-700">GitHub</label>
                <input
                  id="mp-github"
                  type="text"
                  value={formState.github_url ?? ""}
                  onChange={(e) => updateForm({ github_url: e.target.value || null })}
                  placeholder="https://github.com/..."
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div className="md:col-span-2">
                <label htmlFor="mp-portfolio" className="block text-xs font-medium text-slate-700">Portfólio / Site</label>
                <input
                  id="mp-portfolio"
                  type="text"
                  value={formState.portfolio_url ?? ""}
                  onChange={(e) => updateForm({ portfolio_url: e.target.value || null })}
                  placeholder="https://..."
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>

              <div className="md:col-span-2">
                <label htmlFor="mp-base-summary" className="block text-xs font-medium text-slate-700">
                  Resumo Profissional Base
                </label>
                <textarea
                  id="mp-base-summary"
                  rows={4}
                  value={formState.base_summary}
                  onChange={(e) => updateForm({ base_summary: e.target.value })}
                  placeholder="Descreva sua trajetória real, principais resultados e foco profissional deste perfil..."
                  className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-900 focus:outline-none"
                />
              </div>
            </div>
          </div>
        )}

        {activeTab === "experiences" && (
          <ExperienceEditor
            experiences={formState.experiences}
            onChange={(experiences) => updateForm({ experiences })}
          />
        )}

        {activeTab === "education" && (
          <EducationEditor
            education={formState.education}
            onChange={(education) => updateForm({ education })}
          />
        )}

        {activeTab === "skills" && (
          <SkillsEditor
            skills={formState.skills}
            onChange={(skills) => updateForm({ skills })}
          />
        )}

        {activeTab === "projects" && (
          <ProjectsAndCertificationsEditor
            projects={formState.projects}
            certifications={formState.certifications}
            onProjectsChange={(projects) => updateForm({ projects })}
            onCertificationsChange={(certifications) => updateForm({ certifications })}
          />
        )}
      </form>

      <ResumeImportModal
        isOpen={isImportOpen}
        onClose={() => setIsImportOpen(false)}
        onApplyDraft={handleApplyImportDraft}
      />
    </div>
  );
}
