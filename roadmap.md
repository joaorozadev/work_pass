# Roadmap de Implementação — WorkPass

> Plano dividido em 5 fases incrementais. Cada fase entrega valor funcional testável do início ao fim, mantendo custo operacional R$ 0.

---

## Fase 1 — Fundação, PostgreSQL 16 e Perfil Mestre
**Objetivo:** Infraestrutura local rodando com banco de dados pronto, API base e cadastro/importação do Currículo Mestre.

- [x] **Infraestrutura & Configuração:**
  - [x] Subir container `workpass_postgres` (`pgvector/pgvector:pg16`) na porta `5435` via `docker compose up -d` (mais `workpass_postgres_test` isolado na porta `5436`).
  - [x] Inicializar projeto Python (`backend/pyproject.toml` com `uv`) com FastAPI, SQLAlchemy 2.0 Async, `asyncpg`, Pydantic v2 e Alembic.
  - [x] Inicializar projeto Frontend (`frontend/`) com React, TypeScript, Vite, Tailwind CSS e `lucide-react`.
- [x] **Modelagem & Migrações Alembic:**
  - [x] Criar os 5 modelos canônicos em `backend/app/models/`: `MasterProfile`, `JobPosting`, `Application`, `TailoredResume`, `EmailEvent`.
  - [x] Gerar e aplicar a primeira migração Alembic (`alembic upgrade head`).
- [x] **Módulo de Perfil Mestre:**
  - [x] Endpoints REST para criar, editar, definir padrão, excluir e consultar múltiplos `MasterProfile` (ex.: *Backend* e *Dados*).
  - [x] Importador automático de currículo atual (upload PDF/DOCX via `pdfplumber`/`python-docx` -> extração estruturada determinística para revisão).
  - [x] Tela Frontend **Perfil Mestre** em PT-BR (sem emojis) para manter experiências, projetos, formação, links e skills reais.

---

## Fase 2 — Coletor de Vagas Brasil e Score ATS Determinístico
**Objetivo:** Buscar vagas automaticamente nos principais portais do Brasil e ranqueá-las por aderência real sem gastar cota de IA.

- [x] **Coletores Multi-Fonte Brasil (`backend/app/services/collectors/`):**
  - [x] Integrador direto com API JSON pública da **Gupy**.
  - [x] Wrapper assíncrono com controle de rate limit para **`python-jobspy`** (**LinkedIn BR, Indeed BR, Glassdoor BR**).
  - [x] Parsers leves para **Programathor, Vagas.com e Inhire**.
  - [x] Extrator universal por URL ou texto colado manualmente (`MANUAL_URL`).
  - [x] Deduplicador via `dedup_hash` e agendamento periódico com `APScheduler`.
- [x] **Motor ATS Determinístico (`ats_scorer.py`):**
  - [x] Extração local de hard skills, senioridade e palavras-chave da descrição da vaga com dicionário de sinônimos PT-BR/EN.
  - [x] Cálculo do score (0–100%) e detalhamento (`matched_skills` vs `missing_skills`) salvo em `ats_breakdown`.
- [x] **Tela Radar de Vagas:**
  - [x] Listagem com filtros (fonte, modalidade remoto/híbrido/presencial, senioridade, score mínimo, busca textual).
  - [x] Botão "Buscar Vagas Agora", modal "Capturar Vaga por Link/Texto" e indicador visual de compatibilidade ATS.

---

## Fase 3 — Roteador LLM Gratuito, Estúdio de Adaptação e Exportação PDF/DOCX
**Objetivo:** Adaptar o currículo sem alucinação para cada vaga/empresa e gerar arquivos limpos para Gupy/ATS.

- [x] **Roteador LLM Custo Zero (`llm_router.py`):**
  - [x] Cadeia de fallback automático: `Google Gemini Free Tier` -> `Groq Free Tier` -> `Ollama Local`.
  - [x] Monitoramento básico de status/provedor utilizado por requisição.
- [x] **Motor de Adaptação Anti-Alucinação (`tailor_service.py`):**
  - [x] Prompt estrito ancorado apenas nos fatos reais do `MasterProfile`.
  - [x] Recálculo automático do Score ATS após adaptação (`ats_score_before` vs `ats_score_after`).
  - [x] Geração de `recruiter_pitch` (abordagem para LinkedIn/Gupy) e `why_company_answer` (resposta contextualizada para a empresa).
- [x] **Gerador de Documentos ATS-Clean (`resume_exporter.py`):**
  - [x] Template HTML/CSS de coluna única otimizado para leitores ATS e exportação para **PDF** (`fpdf2` UTF-8 sem DLL externa no Windows) e **DOCX** (`python-docx`).
- [x] **Tela Estúdio de Adaptação Lado a Lado:**
  - [x] Esquerda: requisitos da vaga, skills encontradas e lacunas reais (`missing_skills`).
  - [x] Direita: editor interativo do currículo adaptado + visualização prévia + download PDF/DOCX em 1 clique + aba de mensagens prontas para copiar.

---

## Fase 4 — Painel Kanban e Rastreamento Automático de E-mails (IMAP Read-Only)
**Objetivo:** Acompanhar todo o funil de candidaturas e receber atualizações automáticas de retornos direto da caixa de entrada.

- [x] **Painel Kanban de Candidaturas:**
  - [x] Colunas em PT-BR: `Salvas`, `Adaptando CV`, `Candidatura Enviada`, `Triagem / RH`, `Teste Técnico`, `Entrevista`, `Proposta`, `Rejeitada / Encerrada`.
  - [x] Drag-and-drop fluido com `@dnd-kit`, histórico de movimentações, notas e acesso rápido ao currículo PDF/DOCX enviado para aquela vaga específica.
- [x] **Sincronizador IMAP Somente Leitura (`imap_tracker.py`):**
  - [x] Conexão segura via `imap.select("INBOX", readonly=True)` usando Senha de App (Gmail/Outlook/iCloud).
  - [x] Pré-filtro local de privacidade (apenas domínios ATS, empresas do Kanban e termos de RH).
  - [x] Classificador via `llm_router` para detectar etapa, link de entrevista, prazos e nome do recrutador.
  - [x] Reconciliação automática: move o card existente no Kanban ou cria um novo card automaticamente caso a candidatura tenha sido feita por fora, exibindo a timeline de e-mails no detalhe do card.
- [x] **Tela de Configurações:**
  - [x] Cadastro e teste de conexão IMAP, chaves gratuitas Gemini/Groq, URL do Ollama e preferências padrão de busca de vagas (cargos, cidades/remoto, intervalo de sincronização).

---

## Fase 5 — Experiência Guiada, Estúdio ATS Avançado, Preparação para Entrevistas e Release GitHub
**Objetivo:** Tornar o WorkPass acessível do zero para iniciantes e para uso em dupla/multiprofissão no mesmo PC, ampliar o controle ATS no Estúdio, adicionar Preparador de Entrevistas factual, backup portátil e documentação completa para GitHub.

- [x] **Evolução de Esquema & Contratos (`0003_release_enhancements`):**
  - [x] Migração Alembic aditiva sobre `0002_app_status_history`: `applications.master_profile_id` (FK `master_profiles.id` `ON DELETE SET NULL`), `applications.interview_prep` (`JSONB`) e `tailored_resumes.initial_tailored_content` (`JSONB`).
  - [x] Atualização dos modelos SQLAlchemy 2.0 `Mapped[]` (`lazy="raise"`) e novos schemas Pydantic v2 (`dashboard.py`, `TailoredAtsBreakdown`, `TailorOptimizeAtsRequest`, `TailorPromoteSkillRequest`, `InterviewPrepRead`, `MasterProfileBackupBundle`).
- [x] **Backend — Visão Geral & Backup Portátil de Perfis:**
  - [x] `dashboard_service.py` e rota `GET /api/v1/dashboard/summary` com agregações leves (`OnboardingChecklistStatus`, `FunnelMetricsSummary`, top 5 prazos e top 5 vagas).
  - [x] `master_profile_service.py` e rotas `GET /api/v1/master-profiles/export.json` e `POST /api/v1/master-profiles/import-json` com resolução de colisões de nome e proteção de `is_default` único.
- [x] **Backend — Estúdio ATS Avançado & 3 Templates ATS-Clean:**
  - [x] `tailor_service.py` e rotas `POST /api/v1/tailor/{resume_id}/optimize-ats`, `/promote-skill` (exigindo `confirmed_real_experience=True` + sincronização opcional ao `MasterProfile`) e `/restore-ai-version` (rollback para `initial_tailored_content`), com inclusão de `highlighted_skills` no `TailoredAtsBreakdown`.
  - [x] `resume_exporter.py` com 3 estilos em coluna única ATS-Clean (`classic`, `compact`, `modern`) para HTML, PDF (`fpdf2`) e DOCX (`python-docx`).
- [x] **Backend — Kanban Multiusuário, CSV & Preparador de Entrevistas:**
  - [x] `application_service.py` e `job_service.py` com vínculo `master_profile_id`, filtros no Kanban (`master_profile_id`, `platform`, `has_deadline`, `has_resume`), `profile_id` em `save-application` e rota `GET /api/v1/applications/export.csv` (`utf-8-sig`, `;`, BRT e sanitização anti CSV-injection).
  - [x] `interview_prep_service.py` e rotas `POST/GET /api/v1/applications/{application_id}/interview-prep` gerando roteiro STAR ancorado exclusivamente em experiências reais do `MasterProfile` e validação anti-alucinação.
- [x] **Documentação para GitHub & Modelo de Ambiente:**
  - [x] `README.md` em PT-BR explicando pré-requisitos do zero (incluindo Docker Desktop Windows/Mac/Linux), instalação passo a passo, chaves gratuitas Gemini/Groq, Senha de App IMAP, uso em dupla, privacidade/testes isolados e FAQ.
  - [x] Refinamento didático de `.env.example` (preservando todas as variáveis e defaults) e atualização de `PROJECT_ARCHITECTURE.md` e `roadmap.md`.
- [x] **Frontend — Onboarding, Ajuda Contextual, Estúdio & Kanban Evoluídos (Onda 2):**
  - [x] Nova tela inicial `Visão Geral`, modal `Como usar` em todas as telas, guias nas `Configurações`, remoção de jargões internos/técnicos e botões de backup JSON em `Perfis`.
  - [x] Estúdio com diagnóstico dos 4 pilares, Otimizador ATS, promoção assistida de lacunas, editor completo, modo `Lado a Lado`, seletor dos 3 estilos ATS-Clean e restauração da versão da IA.
  - [x] Kanban com barra de KPIs, alertas de prazo/tempo parado, filtro por Perfil/Candidato, alternância Quadro/Lista, exportação CSV e aba `Preparação para Entrevista`.
- [x] **Verificação QA Ponta a Ponta (Onda 3):**
  - [x] Novos testes automatizados (`test_dashboard_api.py`, `test_interview_prep_api.py` e expansão de `test_tailor_api.py`, `test_applications_api.py`, `test_master_profiles_api.py`) rodando contra o container isolado na porta `5436`.
  - [x] Bateria final (`uv run ruff check`, `uv run pytest -v`, `npx tsc --noEmit`, `npm run build`, verificação de zero emojis/jargões internos no frontend e `.env` fora do Git).
