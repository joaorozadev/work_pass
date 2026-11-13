# Diretrizes e Protocolos Mandatórios para Agentes de IA — WorkPass

> **LEITURA OBRIGATÓRIA ANTES DE INICIAR QUALQUER TAREFA**  
> Todo agente de IA que iniciar uma sessão no repositório **WorkPass** deve consultar e cumprir estritamente este documento, o [PROJECT_ARCHITECTURE.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/PROJECT_ARCHITECTURE.md) e o [roadmap.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/roadmap.md).

---

## 1. Documentos Obrigatórios

1. **[PROJECT_ARCHITECTURE.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/PROJECT_ARCHITECTURE.md)**: Arquitetura técnica, decisões de stack custo-zero, modelagem do PostgreSQL 16 e fluxos dos motores (Coletor BR, ATS Determinístico, LLM Router, IMAP Read-Only).
2. **[roadmap.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/roadmap.md)**: Fases de implementação e checklist de entregas.

---

## 2. Regras Invioláveis de Banco de Dados e Persistência

* **PostgreSQL 16 + pgvector como Banco Único:** O projeto utiliza exclusivamente PostgreSQL 16 (`pgvector/pgvector:pg16` na porta `5435:5432`) via SQLAlchemy 2.0 Assíncrono (`asyncpg`) com sintaxe declarativa `Mapped[]`.
* **Evolução de Esquema Limpa:** **PROIBIDO** embutir comandos SQL DDL (`ALTER TABLE`, `CREATE TABLE` manuais) no código da aplicação (`main.py`, serviços ou endpoints). Os modelos declarativos em `backend/app/models/*.py` são a única fonte canônica da verdade e toda alteração de schema deve ser gerada via **Alembic** (`alembic/versions/`).
* **Sem Lazy Loading Síncrono:** Em relacionamentos assíncronos do SQLAlchemy 2.0, utilize sempre eager loading explícito (`selectinload` / `joinedload`) ou verifique presença em `self.__dict__`.
* **Preservação de Dados Locais:** Nunca execute comandos destrutivos (`TRUNCATE`, `DROP TABLE`, `DELETE` em massa) na base de desenvolvimento do usuário (`workpass_db`). Testes automatizados devem rodar sempre contra uma base/container isolado de testes.
* **Timestamps em UTC:** Toda coluna temporal no banco deve usar `DateTime(timezone=True)` em UTC, convertida para o fuso local brasileiro (BRT / UTC-3) no frontend através de helpers centralizados.

---

## 3. Regras de Negócio, Privacidade e Integridade

### 3.1. Regra de Ouro Anti-Alucinação na Adaptação de Currículo
* O **Perfil Mestre** (`master_profiles`) é a única fonte da verdade sobre o histórico do candidato.
* Ao adaptar um currículo para uma vaga, a IA **JAMAIS** pode inventar empresas, cargos, períodos, diplomas, certificações, métricas numéricas ou tecnologias que não existam no Perfil Mestre.
* O trabalho da IA deve se limitar a: reescrever o resumo profissional, selecionar e reordenar os *bullet points* reais mais aderentes à vaga, adequar a nomenclatura técnica (quando fiel ao que o usuário realmente fez) e gerar textos de apoio (`recruiter_pitch`, `why_company_answer`).
* Requisitos da vaga ausentes no Perfil Mestre devem ser destacados visualmente como **lacunas (`missing_skills`)** para revisão humana, nunca adicionados silenciosamente.

### 3.2. Regra de Ouro de Privacidade e Segurança no IMAP
* Toda conexão IMAP deve selecionar a caixa em modo estritamente somente leitura: `imap.select("INBOX", readonly=True)`. O sistema nunca pode marcar e-mails como lidos, mover mensagens, responder ou apagar qualquer item da caixa de entrada do usuário.
* **Pré-Filtro Local Obrigatório:** Antes de enviar qualquer conteúdo de e-mail para provedores de IA externos (Gemini/Groq), um filtro determinístico local em Python deve aprovar apenas mensagens relacionadas a processos seletivos (domínios de ATS, empresas do Kanban ou palavras-chave de RH). E-mails pessoais, bancários ou promocionais devem ser descartados imediatamente em memória.
* Nunca armazene ou commite senhas de app, tokens ou arquivos `.env`.

### 3.3. Regra de Custo Zero e Resiliência do Roteador LLM
* Toda integração de IA deve passar pelo `llm_router.py` na ordem gratuita configurada (`Gemini Free Tier` -> `Groq Free Tier` -> `Ollama Local`), tratando limites de cota (HTTP 429) e timeouts com fallback automático sem cobrar do usuário.
* O cálculo inicial do **Score ATS (0–100%)** no Radar de Vagas deve ser **100% determinístico em Python** (zero chamadas de LLM durante o scraping em lote) para não esgotar cotas gratuitas.

### 3.4. Padrão de Interface (Frontend PT-BR & Design Sóbrio)
* **100% em Português do Brasil (PT-BR):** Todos os rótulos, colunas do Kanban, status, filtros, mensagens de erro e textos visuais devem estar em PT-BR.
* **Proibição Estrita de Emojis Unicode na UI:** **NUNCA** utilize emojis unicode em botões, títulos, cards, badges, menus ou notificações. Utilize exclusivamente ícones vetoriais do **Lucide** (`lucide-react`) com tipografia limpa e hierarquia clara.
* **Arquivos de Saída ATS-Clean:** Os currículos gerados (PDF e DOCX) devem seguir layout de **coluna única**, sem gráficos de barras de habilidades ou tabelas complexas, garantindo leitura perfeita por sistemas como Gupy, Inhire e Workday.

---

## 4. Checklist Antes de Concluir Qualquer Tarefa

- [ ] Consultou `PROJECT_ARCHITECTURE.md` e `roadmap.md` antes de implementar?
- [ ] Manteve o PostgreSQL 16 assíncrono (`Mapped[]`) sem DDL manual no código e com migração Alembic correspondente?
- [ ] Garantiu que o motor de adaptação respeita estritamente os dados reais do `MasterProfile` (anti-alucinação)?
- [ ] Garantiu `readonly=True` e pré-filtro local de privacidade no módulo IMAP?
- [ ] Garantiu ausência total de emojis unicode na UI (usando `lucide-react`) e 100% dos textos em PT-BR?
- [ ] Rodou `npm run build` no frontend (0 erros TypeScript) e a suíte `pytest` isolada após a alteração?
