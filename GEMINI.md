# Diretrizes Automáticas de Projeto — WorkPass

> Documento carregado automaticamente pelo Antigravity ao abrir o workspace `work_pass`.
> Siga integralmente as instruções abaixo e consulte os documentos oficiais antes de codificar.

## 1. Documentos Canônicos (Leitura Obrigatória)
1. **[PROJECT_ARCHITECTURE.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/PROJECT_ARCHITECTURE.md)**: Arquitetura completa, stack custo zero, modelagem PostgreSQL 16 e fluxos dos motores.
2. **[AGENTS.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/AGENTS.md)**: Protocolos mandatórios, regras de banco de dados, anti-alucinação, privacidade IMAP e UI.
3. **[roadmap.md](file:///C:/Users/João/OneDrive/%C3%81rea%20de%20Trabalho/work_pass/roadmap.md)**: Fases de construção e escopo de cada entrega.

## 2. Invariantes Essenciais
- **Local-First & Custo Zero (R$ 0):** Nenhuma dependência paga ou serviço cloud obrigatório.
- **PostgreSQL 16 (`pgvector/pgvector:pg16`):** Porta `5435:5432` configurada no `docker-compose.yml`, SQLAlchemy 2.0 Async (`asyncpg`) com `Mapped[]` e migrações exclusivamente via Alembic.
- **Coleta BR Híbrida:** API JSON pública da Gupy + `python-jobspy` (LinkedIn BR, Indeed BR, Glassdoor BR) + parsers BR (Programathor, Vagas.com, Inhire) + captura por URL/texto.
- **Score ATS Determinístico + Grounding Estrito:** Score calculado em Python puro; IA (`Gemini Free -> Groq Free -> Ollama`) apenas adapta fatos reais contidos no `master_profiles`, sem jamais inventar experiências ou habilidades.
- **IMAP Somente Leitura + Pré-Filtro Local:** Conexão estritamente `readonly=True` via Senha de App, filtrando localmente e-mails de recrutamento antes de qualquer classificação.
- **UI em PT-BR Sem Emojis:** Interface 100% em Português do Brasil utilizando exclusivamente ícones `lucide-react`.
