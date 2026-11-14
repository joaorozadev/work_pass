# WorkPass — Arquitetura Técnica Canônica (Local-First & Custo Zero)

> **Documento Canônico de Arquitetura**  
> Toda decisão de engenharia, modelagem de dados, integração de IA e fluxo de negócio do **WorkPass** deve respeitar rigorosamente esta especificação.

---

## 1. Visão Geral do Produto

O **WorkPass** é uma plataforma pessoal **Local-First e 100% gratuita (custo operacional R$ 0)** projetada para automatizar o ciclo completo de busca e conquista de vagas no mercado brasileiro:

1. **Coleta Multi-Fonte de Vagas no Brasil:** Busca automatizada e sob demanda no **LinkedIn BR, Gupy, Indeed BR, Glassdoor BR, Inhire, Programathor e Vagas.com**, além de captura manual por URL ou texto colado.
2. **Score ATS Determinístico & Estúdio de Adaptação Sem Alucinação:** Mantém **Perfis Mestres (*Master Profiles*)** estruturados em `JSONB` (permitindo múltiplos perfis por trilha, como *Backend* e *Dados*), calcula um Score ATS (0–100%) determinístico antes de chamar qualquer LLM e adapta currículos com rigor factual (zero invenção de experiências), exportando **PDF e DOCX** de coluna única otimizados para Gupy e outros ATS, além de gerar mensagens para recrutadores e respostas personalizadas.
3. **Painel Kanban com Sincronização Automática de E-mails (IMAP Read-Only):** Monitora a caixa de entrada do usuário em modo **somente leitura** com pré-filtro local de privacidade, identificando confirmações, testes técnicos, entrevistas, propostas ou negativas, atualizando automaticamente os cards no Kanban (e criando novos cards quando detecta candidaturas enviadas por fora da plataforma).

---

## 2. Diagrama de Arquitetura e Fluxo de Dados

```mermaid
flowchart TB
    subgraph Fontes["Fontes Externas (Custo R$ 0)"]
        GUPY["API Pública Gupy (JSON)"]
        JOBSPY["JobSpy (LinkedIn BR, Indeed BR, Glassdoor BR)"]
        BR_SITES["Parsers BR (Programathor, Vagas.com, Inhire)"]
        URL_CLIP["Captura Manual (URL / Texto da Vaga)"]
        IMAP_BOX["Caixa de E-mail (Gmail / Outlook via IMAP Read-Only)"]
    end

    subgraph Backend["Backend Local — FastAPI + Python 3.12 + APScheduler"]
        COLLECTOR["Job Collector & Deduplicador"]
        ATS_ENGINE["Motor ATS Determinístico (Score 0-100% sem LLM)"]
        LLM_ROUTER["Roteador LLM 0-Cost (Gemini Free -> Groq Free -> Ollama)"]
        CV_BUILDER["Gerador PDF / DOCX ATS-Clean (HTML/CSS + python-docx)"]
        EMAIL_SYNC["Worker IMAP + Pré-Filtro Local de Privacidade"]
    end

    subgraph Storage["Persistência Local (Docker)"]
        PG[("PostgreSQL 16 + pgvector\n(JSONB + Full-Text PT-BR)\nPorta 5435")]
        FILES["Storage Local (/data/resumes)\nPDFs e DOCXs Gerados"]
    end

    subgraph Frontend["Frontend Local — React + TypeScript + Vite + Tailwind"]
        RADAR["Radar de Vagas + Filtros & Score ATS"]
        STUDIO["Estúdio de Currículo Lado a Lado + Respostas Gupy"]
        KANBAN["Painel Kanban + Timeline de E-mails Recebidos"]
        MASTER["Editor do Perfil Mestre (Importação de CV)"]
    end

    GUPY & JOBSPY & BR_SITES & URL_CLIP --> COLLECTOR
    COLLECTOR --> PG
    PG --> ATS_ENGINE
    ATS_ENGINE --> RADAR
    RADAR --> STUDIO
    MASTER --> PG
    STUDIO <--> LLM_ROUTER
    STUDIO --> CV_BUILDER
    CV_BUILDER --> FILES
    IMAP_BOX --> EMAIL_SYNC
    EMAIL_SYNC --> LLM_ROUTER
    EMAIL_SYNC --> PG
    PG <--> KANBAN
```

---

## 3. Stack Tecnológica e Decisões Arquiteturais

| Pilar | Escolha Técnica | Justificativa (Foco em R$ 0 e Robustez) |
| :--- | :--- | :--- |
| **Modelo de Execução** | **Local-First** (`localhost` + Docker apenas para PostgreSQL) | Backend e frontend executam nativamente no host (IP residencial evita bloqueios de LinkedIn/Glassdoor contra IPs de datacenters) e garantem privacidade total de currículo e e-mails na máquina local. |
| **Banco de Dados** | **PostgreSQL 16 (`pgvector/pgvector:pg16`)** na porta `5435` (dev) e `5436` (teste isolado) | Suporta escritas concorrentes paralelas (Scraper + Worker IMAP + UI) via MVCC e `asyncpg` sem erros de `database is locked` do SQLite. Oferece `JSONB` com índices GIN, busca textual em Português (`tsvector`) e suporte nativo a vetores (`pgvector`). Container de testes efêmero (`tmpfs`) na porta `5436` garante isolamento físico de `workpass_db`. |
| **Backend & ORM** | **Python 3.12+ (`uv`)**, **FastAPI**, **SQLAlchemy 2.0 Async (`Mapped[]`)**, **Alembic** | API assíncrona de alta performance, gerenciamento rápido via `uv`, tipagem forte com Pydantic v2 e evolução de schema versionada estritamente via Alembic. |
| **Agendamento Background** | **APScheduler Async** embutido no FastAPI | Executa periodicamente a coleta de vagas e a leitura IMAP sem necessidade de subir containers extras de Redis + Celery. |
| **Coleta de Vagas (BR)** | `python-jobspy` + `httpx` + `beautifulsoup4` | Combina `python-jobspy` (`location="Brazil"`, `country_indeed="Brazil"`) para LinkedIn BR, Indeed BR e Glassdoor BR com coleta SSR/JSON em `portal.gupy.io`, endpoints públicos `api.inhire.app`, parsers leves HTML para Programathor e Vagas.com, e extrator universal por URL/texto. |
| **Motor de IA (R$ 0)** | **Roteador Multi-Provider**: Google Gemini Free Tier (`gemini-3.6-flash`) -> Groq Free Tier (`llama-3.3-70b-versatile`) -> Ollama local | Custo zero com excelente fluência em PT-BR e baixa latência na nuvem gratuita, com fallback automático em caso de *rate limit* diário ou ausência de internet. |
| **Geração de Documentos** | `pdfplumber` (importação), HTML/CSS + **WeasyPrint / Playwright** (PDF), `python-docx` (DOCX) | Evita instalações pesadas de LaTeX (~4 GB), produzindo PDFs/DOCXs de coluna única 100% legíveis por parsers ATS como a Gupy. |
| **Rastreamento de E-mail** | `imaplib` (`IMAP4_SSL` em modo `readonly=True`) + Senha de App | Evita expiração semanal de tokens OAuth em modo de teste do Google Cloud, funciona em Gmail, Outlook e iCloud, e não modifica estado nem marca e-mails como lidos. |
| **Frontend** | **React 19 + TypeScript + Vite + Tailwind CSS + `@dnd-kit` + `lucide-react`** | Interface 100% em PT-BR, ágil e sóbria (sem emojis unicode, utilizando exclusivamente ícones vetoriais do Lucide). |

---

## 4. Modelagem do Banco de Dados (PostgreSQL 16)

Todas as tabelas utilizam `UUID` como chave primária e timestamps com timezone UTC (`DateTime(timezone=True)`).

### 4.1. `master_profiles`
Armazena os currículos mestres canônicos do usuário (fonte única da verdade para evitar alucinações, suportando múltiplos perfis como *Backend* e *Dados*).
- `id`: `UUID` (PK)
- `profile_name`: `String` (`UNIQUE`, indexado — ex.: `"Backend"`, `"Dados"`)
- `target_role`: `String | None` — cargo alvo principal deste perfil
- `is_default`: `Boolean` (default `False`, índice único parcial garantindo no máximo um perfil padrão ativo)
- `full_name`: `String`
- `email`: `String`
- `phone`: `String`
- `location`: `String`
- `linkedin_url`: `String | None`
- `github_url`: `String | None`
- `portfolio_url`: `String | None`
- `base_summary`: `Text`
- `experiences`: `JSONB` — lista de objetos `{company, role, start_date, end_date, is_current, location, technologies[], bullets[]}`
- `education`: `JSONB` — lista de objetos `{institution, degree, field, start_date, end_date}`
- `skills`: `JSONB` — objeto categorizado `{languages[], frameworks[], databases[], devops[], tools[], soft_skills[], languages_spoken[]}`
- `projects`: `JSONB` — lista de objetos `{name, role, url, technologies[], description, highlights[]}`
- `certifications`: `JSONB` — lista de objetos `{name, issuer, issue_date, credential_url}`
- `created_at`: `DateTime(timezone=True)`
- `updated_at`: `DateTime(timezone=True)`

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
- `ats_breakdown`: `JSONB` — `{matched_skills[], missing_skills[], title_match_score, domain_keywords_score, recommendations[]}`
- `is_hidden`: `Boolean` (default `False`)
- `scraped_at`: `DateTime(timezone=True)`
- `published_at`: `DateTime(timezone=True) | None`

### 4.3. `applications`
Representa cada card no painel Kanban de acompanhamento de candidaturas.
- `id`: `UUID` (PK)
- `job_posting_id`: `UUID | None` (FK -> `job_postings.id`, `ON DELETE SET NULL`, nullable para permitir criação automática de cards a partir de e-mails de candidaturas feitas por fora)
- `company_name`: `String`
- `role_title`: `String`
- `job_url`: `Text | None`
- `platform`: `String | None` (ex: `Gupy`, `LinkedIn`, `Inhire`, `Direto`)
- `status`: `ENUM` (`SAVED`, `TAILORING`, `APPLIED`, `SCREENING`, `TECHNICAL_TEST`, `INTERVIEW`, `OFFER`, `REJECTED`, `WITHDRAWN`)
- `board_position`: `Integer` (default `0` — ordem do card dentro da coluna do Kanban)
- `applied_at`: `DateTime(timezone=True) | None`
- `created_at`: `DateTime(timezone=True)`
- `last_status_change_at`: `DateTime(timezone=True)`
- `status_history`: `JSONB` (default `[]` — histórico cronológico de transições `{from_status, to_status, changed_at, source, note}`)
- `next_action_date`: `DateTime(timezone=True) | None`
- `notes`: `Text | None`

### 4.4. `tailored_resumes`
Armazena cada versão de currículo adaptada para uma vaga/candidatura específica.
- `id`: `UUID` (PK)
- `master_profile_id`: `UUID | None` (FK -> `master_profiles.id`, `ON DELETE SET NULL` — identifica qual Perfil Mestre originou a versão)
- `application_id`: `UUID` (FK -> `applications.id`, `ON DELETE CASCADE`)
- `job_posting_id`: `UUID | None` (FK -> `job_postings.id`, `ON DELETE SET NULL`, nullable para candidaturas criadas sem vaga no radar)
- `ats_score_before`: `Integer`
- `ats_score_after`: `Integer`
- `tailored_content`: `JSONB` — resumo adaptado, experiências selecionadas/reordenadas com bullets ajustados, skills destacadas
- `recruiter_pitch`: `Text | None` — mensagem pronta de abordagem para recrutador no LinkedIn/Gupy
- `why_company_answer`: `Text | None` — resposta personalizada para *"Por que você quer trabalhar nesta empresa?"*
- `pdf_path`: `String | None`
- `docx_path`: `String | None`
- `llm_provider_used`: `String` (ex: `gemini-3.6-flash`, `groq-llama-3.3-70b`, `ollama`)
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
1. **Gupy (`gupy_collector.py`)**: Consulta assíncrona via `httpx` no portal público de busca da Gupy (`https://portal.gupy.io/job-search/term=...`, extraindo o JSON estruturado de `__NEXT_DATA__` -> `initialJobList.data` e `/_next/data/.../pt/job-search/...json`, visto que o legado `portal.api.gupy.io/api/v1/jobs` foi descontinuado com HTTP 404).
2. **JobSpy (`jobspy_collector.py`)**: Executa `python-jobspy` via `asyncio.to_thread` com `location="Brazil"`, `country_indeed="Brazil"` e `fetch_description=True` para **LinkedIn BR, Indeed BR e Glassdoor BR**, isolando falhas por site para preservar o IP residencial contra HTTP 429.
3. **Parsers BR (`br_portals_collector.py`)**:
   - **Programathor:** Parsing HTML de `https://programathor.com.br/jobs-<slug>` (e `/jobs`) + página de detalhe.
   - **Vagas.com:** Parsing HTML de `https://www.vagas.com.br/vagas-de-<slug>` + página de detalhe.
   - **InHire:** Consulta pública JSON em `https://api.inhire.app/job-posts/public/pages` com header `X-Tenant` para lista configurável de empresas BR (ex.: `olist`, `loggi`, `cora`, `dock`, `warren`, `celcoin`, `stone`).
4. **Captura Universal (`url_extractor.py`)**: Endpoint que aceita uma URL avulsa (incluindo detecção dedicada para links `*.inhire.app`, `*.gupy.io`, Programathor, Vagas.com e JSON-LD genérico) ou texto bruto colado da descrição da vaga, criando um registro `MANUAL_URL` pronto para cálculo de score e adaptação.
5. **Deduplicador (`deduplicator.py`)**: Gera `dedup_hash` normalizado (removendo acentos, pontuação e sufixos comuns de cargo/empresa) para evitar cards duplicados entre plataformas.

### 5.2. Motor ATS Determinístico & Adaptação Anti-Alucinação (`services/ats_scorer.py`, `services/tailor_service.py`)
* **Etapa 1 — Score ATS Determinístico (0 LLM / 0 Latência):**
  $$\text{ATS Score} = 0.45 \times \text{Hard Skills} + 0.25 \times \text{Cargo/Senioridade} + 0.20 \times \text{Palavras-Chave de Domínio} + 0.10 \times \text{Estrutura}$$
  * Utiliza dicionário normalizado de equivalências técnicas PT-BR / EN (ex: `mensageria` $\leftrightarrow$ `RabbitMQ/Kafka`, `containerização` $\leftrightarrow$ `Docker`, `testes automatizados` $\leftrightarrow$ `pytest/jest`).
  * Retorna `matched_skills`, `missing_skills` e recomendações concretas antes de acionar qualquer modelo de IA.
* **Etapa 2 — Roteador de IA Custo Zero (`services/llm_router.py`):**
  * Ordem padrão de prioridade: `Google Gemini Free Tier` $\rightarrow$ `Groq Free Tier` $\rightarrow$ `Ollama Local`.
  * Caso um provedor retorne erro de cota (HTTP 429), timeout ou indisponibilidade, alterna transparentemente para o próximo provedor da cadeia e registra `llm_provider_used`.
* **Etapa 3 — Adaptação com Grounding Estrito:**
  * O prompt do sistema recebe o JSON completo de `master_profiles` e a descrição da vaga.
  * **Invariante inviolável:** É estritamente proibido inventar empresas, datas, cargos, formações acadêmicas, certificações, métricas numéricas ou tecnologias ausentes do `master_profiles`.
  * A IA atua exclusivamente em: reescrever o Resumo Profissional alinhado à vaga, selecionar/reordenar os *bullet points* reais mais aderentes, espelhar a terminologia exata buscada pelo ATS (quando compatível com a experiência real) e redigir o `recruiter_pitch` e o `why_company_answer`.
  * Lacunas reais (`missing_skills`) são apresentadas na UI para decisão explícita do usuário (adicionar ao Perfil Mestre se realmente possuir experiência, ou manter fora).
* **Etapa 4 — Exportação ATS-Clean (`services/resume_exporter.py`):**
  * Templates HTML/CSS minimalistas de **coluna única**, sem tabelas aninhadas, barras gráficas ou imagens decorativas, exportados em **PDF** (`fpdf2` com fontes TrueType UTF-8 sem dependência nativa de GTK no Windows) e **DOCX** (`python-docx`) para máxima taxa de leitura correta em Gupy, Inhire e Workday.

### 5.3. Sincronizador de E-mails IMAP Read-Only (`services/imap_tracker.py`)
1. **Garantia Física de Somente Leitura:** Conecta via `imaplib.IMAP4_SSL` usando Senha de App e executa obrigatoriamente `imap.select("INBOX", readonly=True)`. Nenhum e-mail é marcado como lido, alterado, movido ou apagado.
2. **Pré-Filtro Local de Privacidade (Antes de Qualquer Chamada de IA):**
   * Consulta apenas mensagens novas desde o último `UID` sincronizado.
   * Verifica localmente em Python se o e-mail atende a pelo menos um critério de recrutamento:
     * Remetente de domínio conhecido de ATS (`gupy.io`, `inhire.com.br`, `linkedin.com`, `vagas.com.br`, `solides.com.br`, `kenoby.com`, `greenhouse.io`, `lever.co`, `workday.com`, `pandape.com`); **OU**
     * Nome de alguma empresa presente na tabela `applications`; **OU**
     * Palavras-chave no assunto (`processo seletivo`, `sua candidatura`, `vaga de`, `entrevista`, `teste técnico`, `etapa`, `oportunidade`, `retorno`, `feedback`).
   * E-mails pessoais, bancários ou promocionais são descartados imediatamente em memória.
3. **Classificação e Reconciliação no Kanban:**
   * A LLM extrai JSON estruturado `{company_name, role_title, detected_status, confidence_score, interview_link, deadline, recruiter_name, summary}`.
   * Localiza a candidatura correspondente em `applications` (por empresa + cargo) ou cria automaticamente um novo card caso a candidatura tenha sido feita fora do radar, adicionando o `email_events` na timeline e atualizando a coluna do Kanban.

---

## 6. Estrutura de Diretórios Planejada

```text
work_pass/
├── PROJECT_ARCHITECTURE.md
├── AGENTS.md
├── GEMINI.md
├── roadmap.md
├── docker-compose.yml
├── docker-compose.test.yml
├── .env.example
├── .gitignore
├── data/
│   └── resumes/               # PDFs e DOCXs gerados localmente
├── backend/
│   ├── pyproject.toml
│   ├── uv.lock
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/              # config, database (AsyncSession), scheduler
│   │   ├── models/            # SQLAlchemy 2.0 Mapped[] models
│   │   ├── schemas/           # Pydantic v2 DTOs
│   │   ├── api/               # Routers FastAPI
│   │   └── services/
│   │       ├── collectors/    # Gupy, JobSpy, BR Portals, URL Extractor
│   │       ├── ats_scorer.py
│   │       ├── llm_router.py
│   │       ├── tailor_service.py
│   │       ├── resume_exporter.py
│   │       ├── application_service.py
│   │       ├── imap_tracker.py
│   │       └── settings_service.py
│   └── tests/
└── frontend/
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── components/
        ├── pages/             # Radar, Estúdio CV, Kanban, Perfil Mestre, Configurações
        ├── services/          # Cliente HTTP API
        └── utils/             # Helpers de data UTC->BRT e formatação PT-BR
```
