# Política de Segurança — WorkPass

## Modelo de Execução Local-First

O **WorkPass** foi projetado para execução estritamente local (`127.0.0.1` / `localhost`) em computador pessoal, sem camada nativa de autenticação multi-tenant.

Por segurança:
- **Não exponha** a API FastAPI (`BACKEND_HOST=0.0.0.0`, porta `8000`) nem o PostgreSQL (porta `5435`) diretamente para redes públicas ou internet sem antes alterar credenciais, restringir `CORS_ORIGINS` e adicionar autenticação/proxy reverso com TLS.
- **Nunca versione** o arquivo `.env`, chaves de API (Gemini/Groq), Senhas de App IMAP ou backups de perfis contendo dados pessoais.
- No módulo IMAP, utilize sempre **Senha de App** revogável (nunca a senha principal da sua conta de e-mail).

---

## Como Reportar Vulnerabilidades

Se você encontrar uma vulnerabilidade de segurança neste repositório:

1. **Não abra uma Issue pública** descrevendo o vetor de exploração nem cole arquivos `.env`, tokens ou credenciais.
2. Utilize o recurso **Report a vulnerability** (GitHub Security Advisories) na aba **Security** do repositório, ou entre em contato de forma privada com o mantenedor.
3. Inclua passos claros de reprodução, impacto esperado e, se possível, sugestão de correção.
