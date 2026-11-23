export type HelpSectionId =
  | "dashboard"
  | "master-profile"
  | "radar"
  | "studio"
  | "kanban"
  | "settings";

export interface SectionHelpContent {
  id: HelpSectionId;
  navLabel: string;
  title: string;
  purpose: string;
  steps: string[];
  duoTip: string;
  privacyNote: string;
}

export const HELP_SECTION_ORDER: HelpSectionId[] = [
  "dashboard",
  "master-profile",
  "radar",
  "studio",
  "kanban",
  "settings",
];

export const HELP_CONTENT_BY_SECTION: Record<HelpSectionId, SectionHelpContent> = {
  dashboard: {
    id: "dashboard",
    navLabel: "Visão Geral",
    title: "Como usar a Visão Geral",
    purpose:
      "Reúne em uma única tela os seus primeiros passos na plataforma, os números principais do seu funil de candidaturas, os prazos e entrevistas mais urgentes e as vagas com maior compatibilidade encontradas no Radar.",
    steps: [
      "Siga o checklist Primeiros Passos no topo da tela para cadastrar seu perfil, ativar uma chave gratuita de IA e buscar suas primeiras vagas.",
      "Acompanhe nos 4 cartões centrais quantas candidaturas estão ativas, em entrevista e sua taxa de avanço.",
      "Clique em qualquer item de Próximos Prazos e Entrevistas para abrir a candidatura correspondente direto em Minhas Candidaturas.",
      "Em Melhores Vagas do Radar, clique em uma oportunidade para adaptar seu currículo no Estúdio ou abra o Radar completo.",
    ],
    duoTip:
      "Se duas pessoas ou duas áreas profissionais usam o WorkPass no mesmo computador, crie um perfil separado para cada uma e vincule cada candidatura ao perfil correspondente.",
    privacyNote:
      "Todos os cálculos iniciais de compatibilidade e indicadores do painel rodam localmente no seu banco de dados PostgreSQL, sem enviar seus dados para servidores de terceiros.",
  },
  "master-profile": {
    id: "master-profile",
    navLabel: "Perfis",
    title: "Como usar os Perfis de Currículo",
    purpose:
      "Armazena o histórico oficial e verdadeiro de cada candidato ou área profissional. O WorkPass usa este perfil como única fonte da verdade para calcular compatibilidade e adaptar currículos sem inventar informações.",
    steps: [
      "Clique em Importar PDF/DOCX para preencher um rascunho automático a partir de um currículo existente, ou preencha os dados manualmente.",
      "Revise dados de contato, resumo, experiências, formação, habilidades, projetos e certificações e clique em Salvar Perfil Mestre.",
      "Se tiver mais de uma área ou outra pessoa usando o sistema, clique em Novo Perfil para cadastrar quantos perfis precisar.",
      "Use Exportar Backup (JSON) e Importar Backup (JSON) para guardar uma cópia de segurança dos perfis no seu computador.",
    ],
    duoTip:
      "Dê nomes claros aos perfis, como 'João - Desenvolvedor' e 'Maria - Financeiro', e marque o mais usado como perfil padrão para agilizar a análise no Radar.",
    privacyNote:
      "A extração de arquivos PDF e DOCX acontece localmente na sua máquina, sem envio para a nuvem. Nenhuma empresa, cargo ou habilidade fora do seu perfil é inventada na adaptação.",
  },
  radar: {
    id: "radar",
    navLabel: "Radar de Vagas",
    title: "Como usar o Radar de Vagas",
    purpose:
      "Busca oportunidades nos principais portais brasileiros (Gupy, LinkedIn BR, Indeed BR, Glassdoor BR, InHire, Programathor e Vagas.com), permite capturar links avulsos e calcula automaticamente a compatibilidade com o perfil selecionado.",
    steps: [
      "No topo dos filtros, escolha em 'Perfil avaliado' qual perfil deve ser comparado com as vagas.",
      "Clique em Buscar Vagas Agora para pesquisar automaticamente por cargo ou área, ou em Capturar Vaga por Link/Texto para analisar uma vaga específica.",
      "Use os filtros de modalidade, estado, período, faixa salarial e pontuação mínima para priorizar as melhores oportunidades.",
      "Clique em Salvar Vaga para enviar para Minhas Candidaturas ou em Adaptar CV para abrir direto no Estúdio.",
    ],
    duoTip:
      "Ao trocar o seletor 'Perfil avaliado' no Radar, as pontuações de compatibilidade são recalculadas para a outra pessoa ou área, e ao salvar a vaga ela já fica vinculada a esse perfil.",
    privacyNote:
      "O cálculo de compatibilidade no Radar é 100% matemático e local em Python: nenhuma cota de IA é consumida durante a busca ou filtragem de vagas.",
  },
  studio: {
    id: "studio",
    navLabel: "Estúdio de Currículo",
    title: "Como usar o Estúdio de Currículo",
    purpose:
      "Gera uma versão do seu currículo focada nos requisitos da vaga escolhida sem inventar fatos, permite editar todas as seções lado a lado, otimizar a pontuação para sistemas de triagem e exportar em PDF ou Word (DOCX).",
    steps: [
      "Selecione o perfil de origem e a vaga desejada no painel esquerdo, escolha idioma e estilo visual e clique em Gerar Currículo Adaptado.",
      "Analise os 4 pilares do diagnóstico e, se desejar, use Otimizar para maior ATS ou confirme competências reais que faltaram usando '+ Eu domino'.",
      "Ajuste textos, reordene ou oculte experiências na aba Editor ou Lado a Lado, alternando entre os estilos Clássico, Compacto e Moderno Sóbrio.",
      "Baixe o arquivo final em PDF ou DOCX de coluna única e copie os textos prontos na aba Mensagens Prontas.",
    ],
    duoTip:
      "Em uso compartilhado, confira no painel esquerdo se o perfil selecionado pertence à pessoa dona daquela candidatura antes de gerar o currículo.",
    privacyNote:
      "Proteção anti-alucinação ativa: empresas, cargos, períodos e formações ficam travados ao Perfil Mestre, e o botão Restaurar versão da IA permite voltar ao texto inicial a qualquer momento.",
  },
  kanban: {
    id: "kanban",
    navLabel: "Minhas Candidaturas",
    title: "Como usar Minhas Candidaturas",
    purpose:
      "Organiza todas as candidaturas por etapa do processo seletivo em quadro visual ou lista ordenável, controla prazos, exporta relatórios CSV e gera roteiros de preparação para entrevistas com base no seu histórico real.",
    steps: [
      "Arraste os cartões entre as colunas (ou mude a etapa na visão em Lista) conforme cada processo seletivo avançar.",
      "Clique em um cartão para registrar notas, definir o próximo prazo e vincular o Perfil/Candidato correspondente.",
      "Dentro do cartão, abra a aba Preparação para Entrevista para gerar perguntas prováveis e roteiros de resposta (método STAR) ancorados em suas experiências reais.",
      "Use os filtros por Perfil/Candidato, prazo ou currículo e clique em Exportar CSV para abrir o acompanhamento no Excel.",
    ],
    duoTip:
      "Use o filtro 'Perfil / Candidato' na barra superior para visualizar apenas as vagas de uma pessoa ou área específica, ou veja todas juntas.",
    privacyNote:
      "Quando a sincronização de e-mail está ativa, atualizações de recrutadores entram na linha do tempo do cartão em modo somente leitura, sem modificar sua caixa de entrada.",
  },
  settings: {
    id: "settings",
    navLabel: "Configurações",
    title: "Como usar as Configurações",
    purpose:
      "Permite cadastrar suas chaves gratuitas de IA (Google Gemini e Groq) ou usar o Ollama local, conectar seu e-mail com Senha de App para rastrear retornos e definir termos padrão de busca automática.",
    steps: [
      "Abra o 'Passo a passo rápido' dentro do cartão de IA para criar sua chave gratuita sem cartão de crédito no Google AI Studio ou na Groq.",
      "Opcionalmente, ative o rastreamento de e-mails seguindo o guia de Senha de App para Gmail, Outlook/Hotmail ou iCloud.",
      "Defina os termos de busca padrão que representam sua área profissional e clique em Salvar Configurações.",
      "Use Verificar Provedores e Testar Conexão para confirmar que tudo está funcionando corretamente.",
    ],
    duoTip:
      "As mesmas chaves gratuitas de IA atendem todos os perfis cadastrados no computador, alternando automaticamente entre modelos caso algum atinja o limite temporário.",
    privacyNote:
      "Chaves de API e Senhas de App são salvas exclusivamente no arquivo .env local do seu computador e retornam mascaradas pela API. A leitura de e-mail opera em modo estritamente somente leitura.",
  },
};
