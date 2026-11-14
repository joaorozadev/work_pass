# Roadmap de Implementação — WorkPass

> Plano dividido em 4 fases incrementais. Cada fase entrega valor funcional testável do início ao fim, mantendo custo operacional R$ 0.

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
