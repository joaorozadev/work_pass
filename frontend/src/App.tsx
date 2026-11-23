import { useEffect, useState } from "react";
import {
  AlertCircle,
  Briefcase,
  CheckCircle2,
  Database,
  FileText,
  HelpCircle,
  Kanban,
  LayoutDashboard,
  Radar,
  Settings,
  UserCheck,
} from "lucide-react";
import { HelpModal } from "./components/common/HelpModal";
import type { HelpSectionId } from "./components/common/helpContent";
import { DashboardPage } from "./pages/DashboardPage";
import { KanbanPage } from "./pages/KanbanPage";
import { MasterProfilePage } from "./pages/MasterProfilePage";
import { RadarPage } from "./pages/RadarPage";
import { SettingsPage } from "./pages/SettingsPage";
import { StudioPage } from "./pages/StudioPage";
import { fetchApiHealth, type HealthResponse } from "./services/api";

type NavSection = HelpSectionId;

interface NavItem {
  id: NavSection;
  label: string;
}

const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Visão Geral" },
  { id: "master-profile", label: "Perfis" },
  { id: "radar", label: "Radar de Vagas" },
  { id: "studio", label: "Estúdio de Currículo" },
  { id: "kanban", label: "Minhas Candidaturas" },
  { id: "settings", label: "Configurações" },
];

const HEADER_CONTENT: Record<NavSection, { title: string; subtitle: string }> = {
  dashboard: {
    title: "Visão Geral",
    subtitle:
      "Acompanhe seus primeiros passos, prazos próximos e melhores oportunidades em um só lugar.",
  },
  "master-profile": {
    title: "Perfis",
    subtitle:
      "Gerencie seus perfis de currículo (para diferentes áreas ou mais de uma pessoa) como fonte única da verdade.",
  },
  radar: {
    title: "Radar de Vagas",
    subtitle:
      "Busque vagas nos portais brasileiros, compare a compatibilidade por perfil cadastrado e salve oportunidades no Kanban.",
  },
  studio: {
    title: "Estúdio de Currículo",
    subtitle:
      "Adapte seu currículo sem invenções para cada vaga usando a IA gratuita configurada e exporte em PDF/DOCX compatível com sistemas de triagem.",
  },
  kanban: {
    title: "Minhas Candidaturas",
    subtitle:
      "Acompanhe todo o funil em português, controle prazos, prepare entrevistas e sincronize retornos do seu e-mail.",
  },
  settings: {
    title: "Configurações",
    subtitle:
      "Configure provedores gratuitos de IA, leitura segura de e-mail com Senha de App e preferências padrão de busca.",
  },
};

function renderNavIcon(id: NavSection) {
  const props = { className: "h-4 w-4 shrink-0" };
  switch (id) {
    case "dashboard":
      return <LayoutDashboard {...props} />;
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
  const [activeSection, setActiveSection] = useState<NavSection>("dashboard");
  const [studioJobId, setStudioJobId] = useState<string | null>(null);
  const [studioApplicationId, setStudioApplicationId] = useState<string | null>(null);
  const [kanbanApplicationId, setKanbanApplicationId] = useState<string | null>(null);
  const [isHelpOpen, setIsHelpOpen] = useState(false);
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
            err instanceof Error ? err.message : "Falha ao verificar conexão com o servidor.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  function navigateToSection(nextSection: NavSection) {
    if (nextSection !== "kanban") {
      setKanbanApplicationId(null);
    }
    setActiveSection(nextSection);
  }

  const headerInfo = HEADER_CONTENT[activeSection];

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside className="flex w-64 shrink-0 flex-col border-r border-slate-200 bg-white">
        <div className="flex items-center gap-2.5 border-b border-slate-200 px-5 py-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-slate-900 text-white">
            <Briefcase className="h-4 w-4" />
          </div>
          <div>
            <p className="text-sm font-semibold tracking-tight text-slate-900">WorkPass</p>
            <p className="text-xs text-slate-500">Gestor Inteligente de Vagas</p>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Navegação principal">
          {NAV_ITEMS.map((item) => {
            const isActive = activeSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={isActive ? "page" : undefined}
                onClick={() => navigateToSection(item.id)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm font-medium transition ${
                  isActive
                    ? "bg-slate-900 text-white"
                    : "text-slate-700 hover:bg-slate-100"
                }`}
              >
                {renderNavIcon(item.id)}
                <span>{item.label}</span>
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
              <span>Sistema conectado</span>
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
                : activeSection === "dashboard"
                  ? "max-w-6xl"
                  : "max-w-5xl"
          }`}
        >
          <header className="mb-6 flex flex-wrap items-start justify-between gap-4 border-b border-slate-200 pb-4">
            <div>
              <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
                {headerInfo.title}
              </h1>
              <p className="mt-1 text-sm text-slate-600">{headerInfo.subtitle}</p>
            </div>

            <button
              type="button"
              onClick={() => setIsHelpOpen(true)}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 hover:text-slate-900"
            >
              <HelpCircle className="h-4 w-4 text-slate-600" />
              <span>Como usar</span>
            </button>
          </header>

          {activeSection === "dashboard" ? (
            <DashboardPage
              onNavigate={(section) => navigateToSection(section)}
              onOpenStudioJob={(jobId) => {
                setStudioJobId(jobId);
                setStudioApplicationId(null);
                setKanbanApplicationId(null);
                setActiveSection("studio");
              }}
              onOpenKanbanApplication={(applicationId) => {
                setKanbanApplicationId(applicationId);
                setActiveSection("kanban");
              }}
            />
          ) : activeSection === "radar" ? (
            <RadarPage
              onOpenStudio={(jobId) => {
                setStudioJobId(jobId);
                setStudioApplicationId(null);
                setKanbanApplicationId(null);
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
              initialApplicationId={kanbanApplicationId}
              onOpenStudio={({ jobId, applicationId }) => {
                setStudioJobId(jobId ?? null);
                setStudioApplicationId(applicationId ?? null);
                setKanbanApplicationId(null);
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

      <HelpModal
        isOpen={isHelpOpen}
        section={activeSection}
        onClose={() => setIsHelpOpen(false)}
      />
    </div>
  );
}
