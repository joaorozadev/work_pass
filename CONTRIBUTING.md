# Contribuindo com o WorkPass

Obrigado pelo interesse em contribuir com o **WorkPass**. Antes de abrir um Pull Request ou Issue, leia as diretrizes abaixo para manter a consistência técnica, a privacidade e o foco *Local-First* do projeto.

---

## Princípios do Projeto

- **Local-First e Custo Zero:** evite introduzir dependências pagas ou serviços obrigatórios em nuvem.
- **Anti-Alucinação Estrita:** o Perfil Mestre (`master_profiles`) é a única fonte da verdade na adaptação de currículos e na preparação para entrevistas.
- **IMAP Somente Leitura:** o rastreamento de e-mails deve manter `readonly=True` e pré-filtro local de privacidade.
- **Banco de Dados e Migrações:** utilize PostgreSQL 16 + SQLAlchemy 2.0 Assíncrono (`Mapped[]`, sem lazy loading síncrono). Toda alteração de schema deve passar exclusivamente por migrações **Alembic** (`backend/alembic/versions/`).
- **Interface em PT-BR sem Emojis Unicode:** utilize exclusivamente textos em Português do Brasil e ícones vetoriais do `lucide-react`.

Para detalhes de arquitetura e regras completas, consulte [PROJECT_ARCHITECTURE.md](./PROJECT_ARCHITECTURE.md) e [AGENTS.md](./AGENTS.md).

---

## Ambiente de Desenvolvimento e Verificação

1. Faça um fork do repositório e crie uma branch descritiva a partir de `main` (ex.: `feat/novo-filtro-radar` ou `fix/correcao-kanban`).
2. Nunca versione arquivos `.env`, chaves de API, senhas de app ou dados gerados em `data/`.
3. Antes de abrir o Pull Request, execute todas as verificações usando o banco de testes isolado na porta `5436` (nunca contra o banco local de uso `5435`):

```bash
# Subir banco efêmero de testes (porta 5436)
docker compose -f docker-compose.test.yml up -d

# Backend: lint e testes
cd backend
uv run ruff check app tests alembic
uv run pytest -v

# Frontend: checagem de tipos e build de produção
cd ../frontend
npx tsc --noEmit
npm run build
```

---

## Padrão de Commits e Pull Requests

- Utilize **Conventional Commits** (`feat:`, `fix:`, `docs:`, `refactor:`, `test:`, `chore:`).
- Descreva claramente o problema resolvido, os testes executados e, para alterações visuais no frontend, inclua capturas de tela (sem dados pessoais sensíveis).
