# WorkPass — Arquitetura Técnica Canônica (Local-First & Custo Zero)

> **Documento Canônico de Arquitetura**  
> Toda decisão de engenharia, modelagem de dados, integração de IA e fluxo de negócio do **WorkPass** deve respeitar rigorosamente esta especificação.

---

## 1. Visão Geral do Produto

O **WorkPass** é uma plataforma pessoal **Local-First e 100% gratuita (custo operacional R$ 0)** projetada para automatizar o ciclo completo de busca e conquista de vagas no mercado brasileiro — para qualquer área profissional e com suporte a múltiplos perfis no mesmo ambiente local (ex.: múltiplas trilhas da mesma pessoa ou uso compartilhado em dupla no mesmo computador):

1. **Visão Geral (Dashboard) & Onboarding Guiado:** Tela inicial consolidada com checklist progressivo de primeiros passos, métricas do funil Kanban, próximos prazos (incluindo alertas de atraso) e vagas de maior compatibilidade ATS no Radar.
2. **Perfis Mestres Multiprofissão & Backup Portátil:** Mantém **Perfis Mestres (*Master Profiles*)** estruturados em `JSONB` como fonte única da verdade, com importação determinística de PDF/DOCX e exportação/restauração de backup completo em JSON (`workpass-perfis-backup.json`).
3. **Coleta Multi-Fonte de Vagas no Brasil:** Busca automatizada e sob demanda no **LinkedIn BR, Gupy, Indeed BR, Glassdoor BR, Inhire, Programathor e Vagas.com**, além de captura manual por URL ou texto colado.
4. **Score ATS Determinístico & Estúdio de Adaptação Anti-Alucinação:** Calcula um Score ATS (0–100%) determinístico nos 4 pilares antes de chamar qualquer LLM, adapta currículos com rigor factual (zero invenção de experiências), oferece **Otimizador ATS Factual**, promoção assistida de competências com confirmação humana, restauração do snapshot original da IA, editor completo + visualização lado a lado e exportação **PDF e DOCX** de coluna única em **3 estilos ATS-Clean** (`classic`, `compact`, `modern`), além de mensagens para recrutadores e respostas personalizadas.
5. **Painel Kanban, Preparador de Entrevistas & IMAP Read-Only:** Gerencia candidaturas vinculadas opcionalmente a um Perfil Mestre em visualização **Quadro** ou **Lista/Tabela**, exporta CSV (`utf-8-sig` com `;` e proteção anti CSV-injection), gera **roteiro de preparação para entrevistas com IA factual (método STAR)** por vaga e monitora a caixa de entrada em modo **somente leitura** (`readonly=True`) com pré-filtro local de privacidade.

---

## 2. Diagrama de Arquitetura e Fluxo de Dados

```mermaid
flowchart TB
    subgraph Fontes["Fontes Externas (Custo R$ 0)"]
        GUPY["API Pública Gupy (JSON)"]
        JOBSPY["JobSpy (LinkedIn BR, Indeed BR, Glassdoor BR)"]
        BR_SITES["Parsers BR (Programathor, Vagas.com, Inhire)"]
        URL_CLIP["Captura Manual (URL / Texto da Vaga)"]
        IMAP_BOX["Caixa de E-mail (Gmail / Outlook / iCloud via IMAP Read-Only)"]
    end

    subgraph Backend["Backend Local — FastAPI + Python 3.12 + APScheduler"]
        COLLECTOR["Job Collector & Deduplicador"]
        ATS_ENGINE["Motor ATS Determinístico (4 Pilares, 0 LLM)"]
        LLM_ROUTER["Roteador LLM 0-Cost (Gemini Free / Groq Free / Ollama)"]
        TAILOR_ENGINE["Estúdio ATS + Otimizador Factual + Interview Prep"]
        CV_BUILDER["Gerador PDF / DOCX ATS-Clean (fpdf2 + python-docx, 3 Estilos)"]
        DASHBOARD_SVC["DashboardService & Backup JSON de Perfis"]
        EMAIL_SYNC["Worker IMAP + Pré-Filtro Local de Privacidade"]
    end

    subgraph Storage["Persistência Local (Docker)"]
        PG[("PostgreSQL 16 + pgvector\n(JSONB + Full-Text PT-BR)\nPorta 5435 (Dev) / 5436 (Teste)")]
        FILES["Storage Local (/data/resumes)\nPDFs e DOCXs Gerados"]
    end

    subgraph Frontend["Frontend Local — React + TypeScript + Vite + Tailwind"]
        DASH["Visão Geral (Checklist + KPIs + Prazos)"]
        MASTER["Perfis Mestres (Importação CV + Backup JSON)"]
        RADAR["Radar de Vagas + Filtros & Score ATS"]
        STUDIO["Estúdio de Currículo (Lado a Lado + 4 Pilares + 3 Estilos)"]
        KANBAN["Kanban / Lista + CSV + Preparador de Entrevistas"]
        SETTINGS["Configurações Guiadas + Ajuda Contextual"]
    end

    GUPY & JOBSPY & BR_SITES & URL_CLIP --> COLLECTOR
    COLLECTOR --> PG
    PG --> ATS_ENGINE
    PG --> DASHBOARD_SVC
    DASHBOARD_SVC --> DASH
    MASTER <--> PG
    ATS_ENGINE --> RADAR
    RADAR --> STUDIO
    STUDIO <--> TAILOR_ENGINE
    TAILOR_ENGINE <--> LLM_ROUTER
    TAILOR_ENGINE --> CV_BUILDER
    CV_BUILDER --> FILES
    IMAP_BOX --> EMAIL_SYNC
    EMAIL_SYNC --> LLM_ROUTER
    EMAIL_SYNC --> PG
    PG <--> KANBAN
    KANBAN <--> TAILOR_ENGINE
    SETTINGS <--> Backend
```

---

## 3. Stack Tecnológica e Decisões Arquiteturais

| Pilar | Escolha Técnica | Justificativa (Foco em R$ 0 e Robustez) |
| :--- | :--- | :--- |
| **Modelo de Execução** | **Local-First** (`localhost` + Docker apenas para PostgreSQL) | Backend e frontend executam nativamente no host (IP residencial evita bloqueios de LinkedIn/Glassdoor contra IPs de datacenters) e garantem privacidade total de currículo e e-mails na máquina local. |
| **Banco de Dados** | **PostgreSQL 16 (`pgvector/pgvector:pg16`)** na porta `5435` (dev) e `5436` (teste isolado) | Suporta escritas concorrentes paralelas (Scraper + Worker IMAP + UI) via MVCC e `asyncpg` sem erros de `database is locked` do SQLite. Oferece `JSONB` com índices GIN, busca textual em Português (`tsvector`) e suporte nativo a vetores (`pgvector`). Container de testes efêmero (`tmpfs`) na porta `5436` garante isolamento físico de `workpass_db`. |
| **Backend & ORM** | **Python 3.12+ (`uv`)**, **FastAPI**, **SQLAlchemy 2.0 Async (`Mapped[]`)**, **Alembic** | API assíncrona de alta performance, gerenciamento rápido via `uv`, tipagem forte com Pydantic v2 e evolução de schema versionada estritamente via Alembic (`0001` -> `0002` -> `0003`). |
| **Agendamento Background** | **APScheduler Async** embutido no FastAPI | Executa periodicamente a coleta de vagas e a leitura IMAP sem necessidade de subir containers extras de Redis + Celery. |
| **Coleta de Vagas (BR)** | `python-jobspy` + `httpx` + `beautifulsoup4` | Combina `python-jobspy` (`location="Brazil"`, `country_indeed="Brazil"`) para LinkedIn BR, Indeed BR e Glassdoor BR com coleta SSR/JSON em `portal.gupy.io`, endpoints públicos `api.inhire.app`, parsers leves HTML para Programathor e Vagas.com, e extrator universal por URL/texto. |
| **Motor de IA (R$ 0)** | **Roteador Multi-Provider**: fila `performance` intercalando **Google Gemini Free Tier** e **Groq Free Tier** + fallback **Ollama Local** | Custo zero com alta fluência em PT-BR e baixa latência na nuvem gratuita; alterna automaticamente entre modelos gratuitos (modo `performance`, `provider_first` ou lista explícita) diante de HTTP 429 ou indisponibilidade. |
| **Geração de Documentos** | `pdfplumber` (importação), HTML/CSS + **`fpdf2`** (PDF com fontes TrueType UTF-8), `python-docx` (DOCX) | Evita dependências pesadas de LaTeX ou GTK no Windows, produzindo PDFs/DOCXs de coluna única em 3 estilos ATS-Clean (`classic`, `compact`, `modern`) 100% legíveis por parsers ATS como a Gupy. |
| **Rastreamento de E-mail** | `imaplib` (`IMAP4_SSL` em modo `readonly=True`) + Senha de App | Evita expiração semanal de tokens OAuth em modo de teste, funciona em Gmail, Outlook e iCloud (quando habilitado), e não modifica estado nem marca e-mails como lidos. |
| **Frontend** | **React 19 + TypeScript + Vite + Tailwind CSS v4 + `@dnd-kit` + `lucide-react`** | Interface 100% em PT-BR, ágil e sóbria (zero emojis Unicode, utilizando exclusivamente ícones vetoriais do Lucide). |

---

## 4. Modelagem do Banco de Dados (PostgreSQL 16)

Todas as tabelas utilizam `UUID` como chave primária e timestamps com timezone UTC (`DateTime(timezone=True)`). Em relacionamentos assíncronos do SQLAlchemy 2.0, o projeto utiliza `lazy="raise"` com carregamento explícito via `selectinload`/`load_only` para impedir lazy loading síncrono acidental.

**Histórico canônico de migrações Alembic (`backend/alembic/versions/`):**
1. `0001_initial_schema`: criação das 5 tabelas canônicas (`master_profiles`, `job_postings`, `applications`, `tailored_resumes`, `email_events`), enums e índices iniciais.
2. `0002_app_status_history`: adição da coluna `applications.status_history` (`JSONB`, default `'[]'::jsonb`).
3. `0003_release_enhancements`: evolução aditiva adicionando `applications.master_profile_id` (`UUID`, FK `master_profiles.id`, `ON DELETE SET NULL`, índice `ix_applications_master_profile_id`), `applications.interview_prep` (`JSONB`, nullable) e `tailored_resumes.initial_tailored_content` (`JSONB`, nullable).

### 4.1. `master_profiles`
Armazena os currículos mestres canônicos do usuário (fonte única da verdade para evitar alucinações, suportando múltiplos perfis por área profissional ou por pessoa no mesmo ambiente).
- `id`: `UUID` (PK)
- `profile_name`: `String(120)` (`UNIQUE`, indexado — ex.: `"João - Desenvolvedor"`, `"Maria - Financeiro"`)
- `target_role`: `String(160) | None` — cargo alvo principal deste perfil
- `is_default`: `Boolean` (default `False`, índice único parcial `uq_master_profiles_single_default` garantindo no máximo um perfil padrão ativo)
- `full_name`: `String(200)`
- `email`: `String(255)`
- `phone`: `String(60)`
- `location`: `String(160)`
- `linkedin_url`: `String(500) | None`
- `github_url`: `String(500) | None`
- `portfolio_url`: `String(500) | None`
- `base_summary`: `Text`
- `experiences`: `JSONB` — lista de objetos `{company, role, start_date, end_date, is_current, location, technologies[], bullets[]}`
- `education`: `JSONB` — lista de objetos `{institution, degree, field, start_date, end_date}`
- `skills`: `JSONB` — objeto categorizado `{languages[], frameworks[], databases[], devops[], tools[], soft_skills[], languages_spoken[]}`
- `projects`: `JSONB` — lista de objetos `{name, role, url, technologies[], description, highlights[]}`
- `certifications`: `JSONB` — lista de objetos `{name, issuer, issue_date, credential_url}`
- `created_at`: `DateTime(timezone=True)`
- `updated_at`: `DateTime(timezone=True)`
- Relacionamentos (`lazy="raise"`): `tailored_resumes`, `applications` (`passive_deletes=True`)

### 4.2. `job_postings`
Armazena vagas coletadas automaticamente nos portais BR ou capturadas manualmente via URL/texto.
- `id`: `UUID` (PK)
- `external_id`: `String | None`
- `dedup_hash`: `String` (`UNIQUE`, indexado — hash normalizado de título + empresa + plataforma/URL para deduplicação entre fontes)
- `source`: `ENUM` (`LINKEDIN`, `GUPY`, `INDEED`, `GLASSDOOR`, `PROGRAMATHOR`, `VAGAS_COM`, `INHIRE`, `MANUAL_URL`)
- `title`: `String`
- `company_name`: `String`
- `location`: `String | None`
- `work_model`: `ENUM` (`REMOTE`, `HYBRID`, `ONSITE`, `UNSPECIFIED`)
- `seniority`: `String | None`
- `salary_range`: `String | None`
- `url`: `Text`
- `description_raw`: `Text` (com índice `GIN` full-text em Português via `to_tsvector('portuguese', ...)`)
- `extracted_keywords`: `JSONB` (índice `GIN`) — hard skills, requisitos obrigatórios, desejáveis e cultura da empresa
- `ats_score`: `Integer` (`0..100`) — calculado deterministicamente contra o `master_profile`
- `ats_breakdown`: `JSONB` — `{matched_skills[], missing_skills[], hard_skills_score, title_match_score, domain_keywords_score, structure_score, recommendations[]}`
- `is_hidden`: `Boolean` (default `False`)
- `scraped_at`: `DateTime(timezone=True)`
- `published_at`: `DateTime(timezone=True) | None`

### 4.3. `applications`
Representa cada card no painel Kanban de acompanhamento de candidaturas.
- `id`: `UUID` (PK)
- `job_posting_id`: `UUID | None` (FK -> `job_postings.id`, `ON DELETE SET NULL`, nullable para permitir criação automática de cards a partir de e-mails de candidaturas feitas por fora)
- `master_profile_id`: `UUID | None` (FK -> `master_profiles.id`, `ON DELETE SET NULL`, nullable, índice `ix_applications_master_profile_id` — identifica o Perfil Mestre/candidato vinculado ao card; adicionado em `0003_release_enhancements`)
- `company_name`: `String(255)`
- `role_title`: `String(255)`
- `job_url`: `Text | None`
- `platform`: `String(100) | None` (ex: `Gupy`, `LinkedIn`, `Inhire`, `Direto`)
- `status`: `ENUM` (`SAVED`, `TAILORING`, `APPLIED`, `SCREENING`, `TECHNICAL_TEST`, `INTERVIEW`, `OFFER`, `REJECTED`, `WITHDRAWN`)
- `board_position`: `Integer` (default `0` — ordem do card dentro da coluna do Kanban)
- `applied_at`: `DateTime(timezone=True) | None`
- `created_at`: `DateTime(timezone=True)`
- `last_status_change_at`: `DateTime(timezone=True)`
- `status_history`: `JSONB` (default `[]` — histórico cronológico de transições `{from_status, to_status, changed_at, source, note}`)
- `next_action_date`: `DateTime(timezone=True) | None`
- `notes`: `Text | None`
- `interview_prep`: `JSONB | None` (nullable — armazena o roteiro `InterviewPrepRead` gerado e persistido por vaga; adicionado em `0003_release_enhancements`)
- Relacionamentos (`lazy="raise"`): `job_posting`, `master_profile`, `tailored_resumes`, `email_events`

### 4.4. `tailored_resumes`
Armazena cada versão de currículo adaptada para uma vaga/candidatura específica.
- `id`: `UUID` (PK)
- `master_profile_id`: `UUID | None` (FK -> `master_profiles.id`, `ON DELETE SET NULL` — identifica qual Perfil Mestre originou a versão)
- `application_id`: `UUID` (FK -> `applications.id`, `ON DELETE CASCADE`)
- `job_posting_id`: `UUID | None` (FK -> `job_postings.id`, `ON DELETE SET NULL`, nullable para candidaturas criadas sem vaga no radar)
- `ats_score_before`: `Integer`
- `ats_score_after`: `Integer`
- `tailored_content`: `JSONB` — resumo adaptado, headline, experiências selecionadas/reordenadas com bullets ajustados, projetos, formação, certificações, `highlighted_skills`, `target_language` e `template_style` (`"classic" | "compact" | "modern"`)
- `initial_tailored_content`: `JSONB | None` (nullable — snapshot imutável da primeira versão gerada pela IA para permitir rollback seguro em `restore-ai-version`; adicionado em `0003_release_enhancements`)
- `recruiter_pitch`: `Text | None` — mensagem pronta de abordagem para recrutador no LinkedIn/Gupy
- `why_company_answer`: `Text | None` — resposta personalizada para *"Por que você quer trabalhar nesta empresa?"*
- `pdf_path`: `String(500) | None`
- `docx_path`: `String(500) | None`
- `llm_provider_used`: `String(120)` (ex: `gemini:gemini-3.8-flash`, `groq:qwen/qwen3.8-27b`, `ollama`)
- `created_at`: `DateTime(timezone=True)`

### 4.5. `email_events`
Registra os retornos de processos seletivos capturados via IMAP para compor a timeline do card no Kanban.
- `id`: `UUID` (PK)
- `application_id`: `UUID` (FK -> `applications.id`, `ON DELETE CASCADE`)
- `message_uid`: `String` (`UNIQUE`, indexado — garante idempotência e impede reprocessamento do mesmo e-mail)
- `sender_email`: `String`
- `sender_name`: `String | None`
- `subject`: `String`
- `received_at`: `DateTime(timezone=True)`
- `snippet`: `Text`
- `detected_status`: `ENUM` (mesmo ENUM de status de `applications`)
- `confidence_score`: `Float`
- `extracted_metadata`: `JSONB` — `{interview_link, deadline, recruiter_name, action_required, summary}`

---

## 5. Especificação dos Motores Principais

### 5.1. Motor de Coleta Multi-Fonte Brasil (`services/collectors/`)
1. **Gupy (`gupy_collector.py`)**: Consulta assíncrona via `httpx` no portal público de busca da Gupy (`https://portal.gupy.io/job-search/term=...`), extraindo o JSON estruturado de `__NEXT_DATA__` -> `initialJobList.data` e `/_next/data/.../pt/job-search/...json` (já que o legado `portal.api.gupy.io/api/v1/jobs` foi descontinuado com HTTP 404).
2. **JobSpy (`jobspy_collector.py`)**: Executa `python-jobspy` via `asyncio.to_thread` com `location="Brazil"`, `country_indeed="Brazil"` e `fetch_description=True` para **LinkedIn BR, Indeed BR e Glassdoor BR**, isolando falhas por site para preservar o IP residencial contra HTTP 429.
3. **Parsers BR (`br_portals_collector.py`)**:
   - **Programathor:** Parsing HTML de `https://programathor.com.br/jobs-<slug>` (e `/jobs`) + página de detalhe.
   - **Vagas.com:** Parsing HTML de `https://www.vagas.com.br/vagas-de-<slug>` + página de detalhe.
   - **InHire:** Consulta pública JSON em `https://api.inhire.app/job-posts/public/pages` com header `X-Tenant` para lista configurável de empresas BR (ex.: `olist`, `loggi`, `cora`, `dock`, `warren`, `celcoin`, `stone`).
4. **Captura Universal (`url_extractor.py`)**: Endpoint que aceita uma URL avulsa (incluindo detecção dedicada para links `*.inhire.app`, `*.gupy.io`, Programathor, Vagas.com e JSON-LD genérico) ou texto bruto colado da descrição da vaga, criando um registro `MANUAL_URL` pronto para cálculo de score e adaptação.
5. **Deduplicador (`deduplicator.py`)**: Gera `dedup_hash` normalizado (removendo acentos, pontuação e sufixos comuns de cargo/empresa) para evitar cards duplicados entre plataformas.

### 5.2. Motor ATS Determinístico & Adaptação Anti-Alucinação (`services/ats_scorer.py`, `services/tailor_service.py`)
* **Etapa 1 — Score ATS Determinístico nos 4 Pilares (0 LLM / 0 Latência):**
  $$\text{ATS Score} = 0.45 \times \text{Hard Skills} + 0.25 \times \text{Cargo/Senioridade} + 0.20 \times \text{Palavras-Chave de Domínio} + 0.10 \times \text{Estrutura}$$
  * Utiliza dicionário normalizado de equivalências técnicas PT-BR / EN (ex.: `mensageria` $\leftrightarrow$ `RabbitMQ/Kafka`, `containerização` $\leftrightarrow$ `Docker`, `testes automatizados` $\leftrightarrow$ `pytest/jest`).
  * Retorna `matched_skills`, `missing_skills`, os 4 pilares (`hard_skills_score`, `title_match_score`, `domain_keywords_score`, `structure_score`) e recomendações acionáveis.
  * Em `evaluate_tailored_content_ats`, incorpora também `content.highlighted_skills` (deduplicadas) no perfil transitório de avaliação, produzindo `TailoredAtsBreakdown` atualizado a cada geração, edição, otimização ou promoção de competência.
* **Etapa 2 — Roteador de IA Custo Zero (`services/llm_router.py`):**
  * Estratégia padrão `performance` (fila intercalada por qualidade/velocidade/PT-BR entre modelos gratuitos do Google Gemini e da Groq, com fallback para Ollama local), além dos modos `provider_first` ou lista explícita `provedor:modelo`.
  * Caso um modelo/provedor retorne erro de cota (HTTP 429), timeout ou indisponibilidade, alterna transparentemente para o próximo item da fila e registra telemetria em `llm_provider_used`.
* **Etapa 3 — Adaptação, Otimização Factual & Promoção Assistida (`services/tailor_service.py`):**
  * **Grounding Estrito (`_enforce_factual_grounding` + `_sanitize_supporting_text`):** É estritamente proibido inventar empresas, datas, cargos, formações acadêmicas, certificações, métricas numéricas ou tecnologias ausentes do `master_profiles`.
  * **Snapshot Original (`initial_tailored_content`) & Restauração (`POST /api/v1/tailor/{resume_id}/restore-ai-version`):** Toda geração inicial grava um snapshot em `initial_tailored_content`; o endpoint de restauração faz `copy.deepcopy` desse snapshot (ou retorna HTTP 409 se ausente em versões legadas), recalcula o ATS e regenera PDF/DOCX via `asyncio.to_thread`.
  * **Otimizador ATS Factual (`POST /api/v1/tailor/{resume_id}/optimize-ats`):** Analisa os 4 pilares atuais, identifica skills já comprovadas no `MasterProfile` que ficaram subdestacadas, termos de domínio comprovados e métricas reais existentes, aciona `generate_structured_json` com foco cirúrgico nos pilares mais fracos e submete toda a saída a `_enforce_factual_grounding` (preservando `template_style`, `target_language` e `initial_tailored_content`).
  * **Promoção Assistida de Lacuna (`POST /api/v1/tailor/{resume_id}/promote-skill`):** Exige confirmação explícita `confirmed_real_experience: true` (validada em `TailorPromoteSkillRequest`, retornando HTTP 422 caso contrário) para incluir uma competência em `highlighted_skills` e na categoria escolhida de `content.skills`, com sincronização opcional para `MasterProfile.skills`, recálculo ATS e re-exportação.
* **Etapa 4 — Exportação ATS-Clean em 3 Estilos (`services/resume_exporter.py`):**
  * Três estilos visuais de **coluna única**, sem tabelas complexas, barras gráficas ou imagens decorativas, exportados de forma unificada em HTML, **PDF** (`fpdf2` com fontes TrueType UTF-8 sem dependência nativa de GTK no Windows) e **DOCX** (`python-docx`):
    * `classic`: cabeçalho centralizado, linha divisória fina em slate escuro e espaçamento equilibrado (padrão).
    * `compact`: cabeçalho alinhado à esquerda, títulos de experiência inline e margens/entrelinhas enxutas voltadas para caber em 1 página.
    * `modern`: cabeçalho alinhado à esquerda com barra lateral de acento em azul-ardósia (`#1e3a5f`), mantendo 100% de compatibilidade com leitores ATS.

### 5.3. Sincronizador de E-mails IMAP Read-Only (`services/imap_tracker.py`)
1. **Garantia Física de Somente Leitura:** Conecta via `imaplib.IMAP4_SSL` usando Senha de App e executa obrigatoriamente `imap.select("INBOX", readonly=True)`. Nenhum e-mail é marcado como lido, alterado, movido ou apagado.
2. **Pré-Filtro Local de Privacidade (Antes de Qualquer Chamada de IA):**
   * Consulta apenas mensagens novas dentro da janela configurada, descartando em cache de memória (`_discarded_uids_cache`) UIDs não relacionados a recrutamento e ignorando UIDs já gravados em `email_events`.
   * Aprova localmente em Python apenas e-mails que atendam a pelo menos um critério: domínio conhecido de ATS (`gupy.io`, `inhire.com.br`, `linkedin.com`, `vagas.com.br`, `solides.com.br`, `kenoby.com`, `greenhouse.io`, `lever.co`, `workday.com`, `pandape.com`, etc.), nome normalizado de empresa em `applications` (com limite mínimo de tamanho para evitar falsos positivos) ou termos de recrutamento no assunto. E-mails pessoais, bancários ou promocionais são descartados em memória.
3. **Classificação e Reconciliação no Kanban:**
   * Extrai JSON estruturado via `llm_router` (`{company_name, role_title, detected_status, confidence_score, interview_link, deadline, recruiter_name, summary}`).
   * Localiza a candidatura correspondente em `applications` ou cria automaticamente um novo card caso a candidatura tenha sido feita fora do radar, adicionando o `email_events` na timeline e atualizando a coluna (protegida contra regressão indevida de etapa).

### 5.4. Visão Geral (Dashboard) & Backup Portátil de Perfis (`services/dashboard_service.py`, `services/master_profile_service.py`)
1. **Resumo Consolidado (`GET /api/v1/dashboard/summary`):**
   * Executa consultas leves agregadas (`func.count()` + `case(...)`) e listas enxutas (`load_only` + `limit(5)`), evitando carregar blobs `JSONB` pesados ou descrições completas de vagas.
   * Calcula `OnboardingChecklistStatus` (`has_master_profile`, `has_ai_provider_configured` verificando `llm_router.get_llm_providers_status()` com timeout seguro, `has_collected_jobs`, `has_tailored_resume`, `has_kanban_application`, além do indicador opcional `has_imap_configured`), `FunnelMetricsSummary` (candidaturas totais/ativas, entrevistas+testes, propostas, taxa de resposta, prazos próximos em 7 dias e prazos vencidos), `upcoming_deadlines` e `top_jobs`.
2. **Exportação e Restauração JSON de Perfis (`GET /api/v1/master-profiles/export.json` & `POST /api/v1/master-profiles/import-json`):**
   * Rotas fixas declaradas antes de `GET /{profile_id}` em `routes/master_profiles.py` para evitar colisão de path parameter UUID.
   * Exporta um ou todos os perfis em `MasterProfileBackupBundle` (`schema_version = 1`, `exported_at`, `profiles[]`) com header `Content-Disposition: attachment; filename="workpass-perfis-backup.json"`.
   * Na importação, valida cada perfil via Pydantic v2 (`MasterProfileCreate`), resolve colisões de `profile_name` case-insensitive adicionando sufixos `" (Importado)"` / `" (Importado N)"` dentro do limite de 120 caracteres, preserva a restrição única `uq_master_profiles_single_default` (`is_default=False` se já houver perfil padrão na base) e retorna `MasterProfileImportJsonResult`.

### 5.5. Kanban Estendido, Exportação CSV e Preparador de Entrevistas (`services/application_service.py`, `services/interview_prep_service.py`)
1. **Vínculo com Perfil Mestre, Filtros & Exportação CSV:**
   * `applications.master_profile_id` é carregado via `selectinload(Application.master_profile).load_only(MasterProfile.id, MasterProfile.profile_name)` na listagem e no detalhe, permitindo organizar candidaturas por pessoa/área.
   * `POST /api/v1/jobs/{job_id}/save-application?profile_id=...` vincula o card recém-criado (ou preenche um existente sem perfil) ao perfil ativo no Radar.
   * `GET /api/v1/applications` e `GET /api/v1/applications/export.csv` (declarada antes de `GET /{application_id}`) compartilham os mesmos filtros: `status`, `search`, `master_profile_id`, `platform`, `has_deadline` e `has_resume`.
   * A exportação CSV gera bytes `utf-8-sig` (BOM) com delimitador `;` (compatível com Excel PT-BR), datas convertidas de UTC para BRT (`UTC-3`) e sanitização anti CSV-injection (prefixando `'` em células iniciadas por `=`, `+`, `-`, `@`, `\t` ou `\r`).
2. **Preparador de Entrevistas Factual (`services/interview_prep_service.py`):**
   * `POST /api/v1/applications/{application_id}/interview-prep` resolve o `MasterProfile` na cascata `payload.master_profile_id -> application.master_profile_id -> último TailoredResume.master_profile_id -> perfil padrão`.
   * Gera via `llm_router` um roteiro `InterviewPrepRead` com 6 perguntas distribuídas nas categorias `tecnica`, `comportamental`, `projeto` e `negocio`, explicação de motivo (`why_asked`), roteiro `STAR` ancorado exclusivamente em experiências/projetos reais (`grounded_experience_ref`), dicas para responder com honestidade sobre eventuais lacunas (`gaps_preparation_tips`) e perguntas estratégicas ao recrutador (`questions_to_ask_recruiter`).
   * Reutiliza `_extract_profile_metric_tokens` e `_sanitize_supporting_text` de `tailor_service.py`, além de validar `grounded_experience_ref` contra registros reais do `MasterProfile`, emitindo avisos em `anti_hallucination_warnings` e persistindo em `applications.interview_prep` (`JSONB`) para leitura instantânea via `GET /api/v1/applications/{application_id}/interview-prep`.

---

## 6. Estrutura de Diretórios e Endpoints REST (`/api/v1`)

### 6.1. Estrutura de Diretórios

```text
work_pass/
├── README.md                  # Guia completo em PT-BR para instalação e uso do zero
├── PROJECT_ARCHITECTURE.md    # Especificação técnica canônica (este documento)
├── AGENTS.md                  # Protocolos obrigatórios para agentes de IA
├── GEMINI.md                  # Diretrizes automáticas do workspace
├── roadmap.md                 # Plano incremental e acompanhamento das entregas
├── docker-compose.yml         # PostgreSQL 16 + pgvector (dev - porta 5435)
├── docker-compose.test.yml    # PostgreSQL 16 efêmero tmpfs (testes - porta 5436)
├── .env.example               # Modelo comentado de variáveis de ambiente
├── .gitignore                 # Mantém .env, data/, node_modules/ e .venv/ fora do Git
├── data/
│   └── resumes/               # PDFs e DOCXs gerados localmente
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   │       ├── 0001_initial_schema.py
│   │       ├── 0002_add_application_status_history.py
│   │       └── 0003_release_enhancements.py
│   ├── app/
│   │   ├── main.py
│   │   ├── core/              # config, database (AsyncSession), scheduler
│   │   ├── models/            # SQLAlchemy 2.0 Mapped[] (5 tabelas canônicas + enums)
│   │   ├── schemas/           # Pydantic v2 DTOs (incl. dashboard.py)
│   │   ├── api/
│   │   │   ├── router.py      # Agregador v1 (/api/v1)
│   │   │   └── routes/        # dashboard, master_profiles, jobs, tailor, applications, emails, settings
│   │   └── services/
│   │       ├── collectors/    # gupy, jobspy, br_portals, url_extractor, deduplicator, orchestrator
│   │       ├── ats_scorer.py
│   │       ├── dashboard_service.py
│   │       ├── llm_router.py
│   │       ├── tailor_service.py
│   │       ├── resume_exporter.py
│   │       ├── resume_importer.py
│   │       ├── application_service.py
│   │       ├── interview_prep_service.py
│   │       ├── job_service.py
│   │       ├── master_profile_service.py
│   │       ├── imap_tracker.py
│   │       └── settings_service.py
│   └── tests/                 # Suíte pytest isolada (porta 5436)
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── components/
        │   ├── common/        # FeedbackBanner, HelpModal, helpContent
        │   ├── master-profile/# ProfileSelectorBar, ResumeImportModal, editores
        │   ├── radar/         # CollectJobsModal, ManualCaptureModal, RadarFilterBar, JobCard, JobDetailDrawer
        │   ├── studio/        # AtsDiagnosticsCard, TailorContextPanel, TailoredResumeEditor, ResumeAtsPreview, MessagesTabPanel
        │   └── kanban/        # KanbanKpiBar, KanbanColumn, KanbanCard, KanbanTableView, ApplicationDetailModal, InterviewPrepPanel, NewApplicationModal
        ├── pages/             # DashboardPage, MasterProfilePage, RadarPage, StudioPage, KanbanPage, SettingsPage
        ├── services/          # Clientes HTTP por domínio (api, dashboard, masterProfiles, jobs, tailor, applications, emails, settings)
        ├── types/             # Contratos TypeScript alinhados aos schemas Pydantic
        └── utils/             # Helpers UTC->BRT, status Kanban, sanitização URL, useEscapeKey
```

### 6.2. Resumo dos Principais Endpoints REST (`/api/v1`)

| Domínio | Método e Rota | Finalidade Principal |
| :--- | :--- | :--- |
| **Saúde** | `GET /health` | Verifica API FastAPI + conectividade real ao PostgreSQL 16 |
| **Visão Geral** | `GET /api/v1/dashboard/summary` | Checklist de onboarding, métricas do funil, próximos prazos e top vagas |
| **Perfis Mestres** | `GET/POST /api/v1/master-profiles`, `GET/PUT/PATCH/DELETE /{profile_id}`, `POST /{profile_id}/set-default`, `POST /import` | CRUD multi-perfil, definição de padrão e importação determinística PDF/DOCX |
| **Backup de Perfis** | `GET /api/v1/master-profiles/export.json`, `POST /api/v1/master-profiles/import-json` | Exportação e restauração de backup JSON com resolução de colisão de nomes |
| **Radar de Vagas** | `GET /api/v1/jobs`, `GET /collector-status`, `POST /collect`, `POST /capture`, `POST /rescore`, `GET/PATCH /{job_id}`, `POST /{job_id}/save-application` | Listagem filtrável por perfil, coleta multi-fonte BR, captura manual, recálculo ATS e envio ao Kanban |
| **Estúdio ATS** | `GET /api/v1/tailor`, `GET /providers-status`, `POST /generate`, `GET/PATCH /{resume_id}`, `GET /{resume_id}/download/{pdf\|docx}` | Geração/edição anti-alucinação e exportação PDF/DOCX nos 3 estilos ATS-Clean |
| **Otimização & Controle** | `POST /api/v1/tailor/{resume_id}/optimize-ats`, `POST /promote-skill`, `POST /restore-ai-version` | Otimização dos 4 pilares ATS, promoção assistida com confirmação humana e rollback para snapshot da IA |
| **Kanban & CSV** | `GET/POST /api/v1/applications`, `GET /export.csv`, `GET/PATCH/DELETE /{application_id}`, `POST /{application_id}/move` | Quadro/Lista com filtros (`master_profile_id`, `platform`, `has_deadline`, `has_resume`) e exportação CSV PT-BR |
| **Entrevistas** | `POST /api/v1/applications/{application_id}/interview-prep`, `GET /api/v1/applications/{application_id}/interview-prep` | Geração e consulta do roteiro de preparação STAR ancorado no Perfil Mestre |
| **E-mail IMAP** | `GET /api/v1/emails/status`, `GET /events`, `POST /test-connection`, `POST /sync` | Status, eventos capturados, teste `readonly=True` e sincronização manual |
| **Configurações** | `GET/PUT /api/v1/settings` | Leitura mascarada e persistência segura no `.env` local |
