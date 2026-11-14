import { useEffect, useState } from "react";
import {
  AlertCircle,
  Briefcase,
  CheckCircle2,
  Database,
  FileText,
  Kanban,
  Radar,
  Settings,
  UserCheck,
} from "lucide-react";
import { KanbanPage } from "./pages/KanbanPage";
import { MasterProfilePage } from "./pages/MasterProfilePage";
import { RadarPage } from "./pages/RadarPage";
import { SettingsPage } from "./pages/SettingsPage";
import { StudioPage } from "./pages/StudioPage";
import { fetchApiHealth, type HealthResponse } from "./services/api";

type NavSection = "master-profile" | "radar" | "studio" | "kanban" | "settings";

interface NavItem {
  id: NavSection;
  label: string;
  phaseLabel: string;
  enabled: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { id: "master-profile", label: "Perfil Mestre", phaseLabel: "Fase 1", enabled: true },
  { id: "radar", label: "Radar de Vagas", phaseLabel: "Fase 2", enabled: true },
  { id: "studio", label: "Estúdio de Currículo", phaseLabel: "Fase 3", enabled: true },
  { id: "kanban", label: "Painel Kanban", phaseLabel: "Fase 4", enabled: true },
  { id: "settings", label: "Configurações", phaseLabel: "Fase 4", enabled: true },
];

function renderNavIcon(id: NavSection) {
  const props = { className: "h-4 w-4 shrink-0" };
  switch (id) {
    case "master-profile":
      return <UserCheck {...props} />;
    case "radar":
      return <Radar {...props} />;
    case "studio":
      return <FileText {...props} />;
    case "kanban":
      return <Kanban {...props} />;
    case "settings":
      return <Settings {...props} />;
  }
}

export default function App() {
  const [activeSection, setActiveSection] = useState<NavSection>("master-profile");
  const [studioJobId, setStudioJobId] = useState<string | null>(null);
  const [studioApplicationId, setStudioApplicationId] = useState<string | null>(null);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchApiHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setHealthError(null);
        }
      })
      .catch((err: unknown) => {
        if (active) {
          setHealth(null);
          setHealthError(
            err instanceof Error ? err.message : "Falha ao verificar status do backend.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="flex w-64 flex-col border-r border-slate-200 bg-white">
        <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Briefcase className="h-4 w-4" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-slate-900">WorkPass</p>
            <p className="text-xs text-slate-500">Local-First ATS</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Navegação principal">
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                disabled={!item.enabled}
                aria-current={isActive ? "page" : undefined}
                onClick={() => item.enabled && setActiveSection(item.id)}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  isActive
                    ? "bg-slate-900 text-white"
                    : item.enabled
                      ? "text-slate-700 hover:bg-slate-100"
                      : "cursor-not-allowed text-slate-400"
                }`}
              >
                <span className="flex items-center gap-2.5">
                  {renderNavIcon(item.id)}
                  <span>{item.label}</span>
                </span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                    isActive
                      ? "bg-slate-700 text-slate-100"
                      : "bg-slate-100 text-slate-500"
                  }`}
                >
                  {item.phaseLabel}
                </span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <Database className="h-3.5 w-3.5 text-slate-500" />
            <span>Status do Sistema</span>
          </div>
          {health ? (
            <div className="mt-2 flex items-center gap-1.5 text-xs text-emerald-700">
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
              <span>API e PostgreSQL conectados</span>
            </div>
          ) : (
            <div className="mt-2 flex items-center gap-1.5 text-xs text-amber-700">
              <AlertCircle className="h-3.5 w-3.5 shrink-0" />
              <span>{healthError ?? "Verificando conexão..."}</span>
            </div>
          )}
        </div>
      </aside>

      <main className="min-w-0 flex-1 p-8">
        <div
          className={`mx-auto ${
            activeSection === "kanban"
              ? "max-w-[1440px]"
              : activeSection === "studio"
                ? "max-w-7xl"
                : "max-w-5xl"
          }`}
        >
          <header className="mb-6 border-b border-slate-200 pb-4">
            <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
              {activeSection === "radar"
                ? "Radar de Vagas Brasil"
                : activeSection === "studio"
                  ? "Estúdio de Adaptação de Currículo"
                  : activeSection === "kanban"
                    ? "Painel Kanban de Candidaturas"
                    : activeSection === "settings"
                      ? "Configurações, Chaves LLM e IMAP"
                      : "Perfis Mestres"}
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              {activeSection === "radar"
                ? "Busque vagas nos portais brasileiros, compare a aderência ATS por trilha (Backend ou Dados) e salve oportunidades no Kanban."
                : activeSection === "studio"
                  ? "Adapte seu currículo sem alucinação para cada vaga usando a cadeia gratuita (Gemini -> Groq -> Ollama) e exporte em PDF/DOCX ATS-Clean."
                  : activeSection === "kanban"
                    ? "Acompanhe todo o funil em PT-BR com arrastar-e-soltar, acesse PDFs adaptados e reconcilie atualizações direto do seu e-mail."
                    : activeSection === "settings"
                      ? "Configure provedores gratuitos de IA, conexão IMAP somente leitura com Senha de App e preferências padrão de busca no Brasil."
                      : "Gerencie suas trilhas de currículo (ex.: Backend e Dados) como fonte única da verdade."}
            </p>
          </header>

          {activeSection === "radar" ? (
            <RadarPage
              onOpenStudio={(jobId) => {
                setStudioJobId(jobId);
                setStudioApplicationId(null);
                setActiveSection("studio");
              }}
            />
          ) : activeSection === "studio" ? (
            <StudioPage
              initialJobId={studioJobId}
              initialApplicationId={studioApplicationId}
            />
          ) : activeSection === "kanban" ? (
            <KanbanPage
              onOpenStudio={({ jobId, applicationId }) => {
                setStudioJobId(jobId ?? null);
                setStudioApplicationId(applicationId ?? null);
                setActiveSection("studio");
              }}
            />
          ) : activeSection === "settings" ? (
            <SettingsPage />
          ) : (
            <MasterProfilePage />
          )}
        </div>
      </main>
    </div>
  );
}
