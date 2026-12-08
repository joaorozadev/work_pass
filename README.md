# WorkPass — Gestor Inteligente de Vagas

> Plataforma pessoal **100% local (*Local-First*) e gratuita (custo R$ 0)** para organizar toda a sua jornada de busca por emprego no Brasil: da coleta automática de vagas à adaptação anti-alucinação de currículos, controle em Kanban, preparação para entrevistas e rastreamento de respostas por e-mail.

---

## Sumário

- [Visão Geral e Principais Módulos](#visão-geral-e-principais-módulos)
- [Instalação Assistida pelo Antigravity (Prompt Pronto)](#instalação-assistida-pelo-antigravity-prompt-pronto)
- [Pré-requisitos (Explicados do Zero)](#pré-requisitos-explicados-do-zero)
- [Instalação Passo a Passo](#instalação-passo-a-passo)
- [Como Abrir o WorkPass no Dia a Dia](#como-abrir-o-workpass-no-dia-a-dia)
- [Configuração Inicial e Uso em Dupla](#configuração-inicial-e-uso-em-dupla)
- [Privacidade, Segurança e Testes Isolados](#privacidade-segurança-e-testes-isolados)
- [Solução de Problemas Comuns (FAQ)](#solução-de-problemas-comuns-faq)
- [Documentação Técnica](#documentação-técnica)
- [Contribuição e Licença](#contribuição-e-licença)

---

## Visão Geral e Principais Módulos

O WorkPass foi pensado para funcionar diretamente no seu computador (sem assinaturas mensais, sem servidores terceiros armazenando seus dados e servindo a **qualquer área profissional** — de tecnologia a administração, finanças, saúde ou negócios).

### O que você encontra dentro do aplicativo

1. **Visão Geral (Dashboard)**
   - Tela inicial com o checklist interativo **Primeiros Passos** (que acompanha automaticamente o que já foi configurado).
   - Indicadores do seu funil (candidaturas ativas, entrevistas/testes, taxa de avanço e prazos próximos ou atrasados).
   - Atalhos diretos para os próximos prazos e para as vagas com maior compatibilidade no Radar.

2. **Perfis (Perfis Mestres Multiprofissão + Backup JSON)**
   - Cada Perfil Mestre reúne sua história profissional real (experiências, projetos, formação, certificações e competências).
   - Permite criar **vários perfis no mesmo computador** — ideal para quem concorre a duas áreas diferentes ou para **duas pessoas usarem juntas no mesmo PC** (por exemplo, um casal).
   - Importação automática a partir de um currículo atual em **PDF** ou **DOCX** para acelerar o preenchimento.
   - Botões para **Exportar Backup (JSON)** e **Importar Backup (JSON)** (`workpass-perfis-backup.json`) com resolução automática de nomes repetidos.

3. **Radar de Vagas BR**
   - Coleta automática e sob demanda em portais brasileiros: **LinkedIn BR, Gupy, Indeed BR, Glassdoor BR, Inhire, Programathor e Vagas.com**.
   - **Captura Manual** por link (URL) ou colando diretamente o texto de qualquer vaga.
   - Calcula localmente o **Score ATS (0–100%)** em Python puro (custo zero de IA) para mostrar o quanto seu perfil combina com cada vaga antes mesmo de você adaptar o currículo.
   - Filtros por fonte, modalidade (remoto, híbrido, presencial), estado (UF), senioridade, período, salário informado, vagas salvas e seleção rápida do perfil que está sendo avaliado.

4. **Estúdio de Currículo (Anti-Alucinação + Otimizador ATS + 3 Estilos)**
   - Adapta seu currículo para cada vaga usando modelos gratuitos de IA com **regra estrita anti-alucinação**: o sistema **nunca** inventa empresas, cargos, datas, diplomas, métricas ou habilidades que não estejam no seu Perfil Mestre.
   - Diagnóstico transparente dos **4 pilares do Score ATS**: Competências Técnicas/Chave (45%), Alinhamento de Cargo e Nível (25%), Contexto e Domínio (20%) e Estrutura e Resultados (10%).
   - Botão **Otimizar para maior ATS** para reforçar seus pontos reais que ainda não estavam destacados.
   - Inclusão assistida de lacunas (`Eu tenho experiência nisso`): se você realmente domina um requisito que esqueceu de cadastrar, confirma explicitamente e pode sincronizar direto no Perfil Mestre.
   - Editor completo de todas as seções, modo **Lado a Lado** (editor + prévia simultâneos), botão **Restaurar versão da IA**, textos prontos (*pitch* para recrutador e resposta para *"Por que quer trabalhar nesta empresa?"*) e exportação em **PDF** e **DOCX** de coluna única em **3 estilos ATS-Clean**: **Clássico**, **Compacto** e **Moderno Sóbrio**.

5. **Minhas Candidaturas (Kanban + Lista + CSV + Preparador de Entrevistas)**
   - Painel Kanban em PT-BR com arrastar e soltar entre colunas (*Salvas*, *Adaptando CV*, *Candidatura Enviada*, *Triagem / RH*, *Teste Técnico*, *Entrevista*, *Proposta*, *Rejeitada*, *Encerrada / Desistida*).
   - Alternância entre visualização em **Quadro** e **Lista/Tabela** ordenável, barra de KPIs, alertas visuais para prazos vencidos/próximos e cards parados há mais de 7 dias.
   - Vínculo opcional de cada candidatura a um **Perfil / Candidato**, filtros rápidos e **Exportação CSV** compatível com Excel em português.
   - **Preparador de Entrevistas:** gera um roteiro personalizado por vaga com perguntas prováveis (técnicas, comportamentais, de projeto e de negócio), respostas guiadas pelo método **STAR** ancoradas exclusivamente nas suas experiências reais, dicas para abordar eventuais lacunas e perguntas estratégicas para fazer ao recrutador.

6. **Rastreamento de E-mails IMAP (Opcional e Somente Leitura)**
   - Quando ativado com uma **Senha de App**, verifica automaticamente sua caixa de entrada (Gmail, Outlook ou iCloud) em modo **estritamente somente leitura** (`readonly=True`).
   - Aplica um filtro local de privacidade antes de classificar qualquer retorno e atualiza seus cards no Kanban (ou cria novos cards para candidaturas feitas fora do Radar).

7. **Configurações Guiadas e Ajuda em Todas as Telas**
   - Painel visual para cadastrar chaves gratuitas de IA, configurar e-mail IMAP e definir termos padrão de busca — sem precisar editar arquivos de código na mão.
   - Botão **"Como usar"** disponível no topo de todas as telas com instruções rápidas.

---

## Instalação Assistida pelo Antigravity (Prompt Pronto)

Se você abriu este repositório no **Google Antigravity** e quer que o próprio agente faça a verificação do ambiente, suba o banco no Docker, instale as dependências e deixe o WorkPass pronto para usar no seu navegador, basta copiar e enviar o prompt abaixo no chat após clonar e abrir a pasta `work_pass`:

```text
Leia os arquivos README.md, AGENTS.md e PROJECT_ARCHITECTURE.md deste repositório e me ajude a colocar o WorkPass para rodar localmente passo a passo (sem alterar dados já existentes e sem expor nenhum arquivo .env).

1. Verifique o que já está instalado e ativo na minha máquina (git, docker, docker compose, docker ps / engine rodando, python 3.12+, uv, node 20+ e npm).
2. Se faltar algum pré-requisito (especialmente Docker Desktop ou WSL2 no Windows) ou se o Docker estiver fechado, me oriente de forma simples o que instalar ou abrir antes de continuar.
3. Com o Docker ativo, execute o setup seguro:
   - Crie o arquivo .env a partir de .env.example apenas se o .env ainda não existir;
   - Suba o PostgreSQL com "docker compose up -d" e confirme que workpass_postgres está healthy na porta 5435;
   - Instale as dependências do backend ("cd backend && uv sync") e aplique as migrações ("uv run alembic upgrade head");
   - Instale as dependências do frontend ("cd frontend && npm install").
4. Inicie o WorkPass (preferencialmente usando `.\start.ps1` no Windows ou `./start.sh` no Linux/macOS, ou iniciando backend e frontend manualmente), confirme se http://127.0.0.1:8000/health está respondendo e me envie o link http://localhost:5173 com um resumo curto de como cadastrar os Perfis (vou usar para mais de uma pessoa/área) e as chaves gratuitas na tela Configurações.
```

> **Quando houver atualizações no repositório no futuro:** você pode pedir ao Antigravity: *"Atualize este repositório com `git pull`, sincronize dependências (`uv sync` e `npm install`), rode `uv run alembic upgrade head` no backend sem apagar meus dados locais e reinicie o WorkPass."*

---

## Pré-requisitos (Explicados do Zero)

### Por que o WorkPass usa Docker?

Se você nunca usou Docker, pense nele como uma "caixinha fechada" que roda programas isolados no seu computador sem sujar o seu sistema operacional.

No WorkPass, o **Docker é usado apenas para rodar o banco de dados PostgreSQL 16**. Você **não** precisa instalar o PostgreSQL na mão, criar usuários no sistema nem configurar serviços do Windows/Linux: um único comando sobe o banco pronto na porta `5435`.

Enquanto isso, a API (Python) e a interface web (React) rodam direto na sua máquina. Isso deixa o sistema leve e faz com que a busca de vagas use a conexão normal da sua casa (evitando bloqueios comuns de portais contra servidores de nuvem).

---

### 1. Git

Necessário para baixar o projeto para o seu computador.

- Baixe e instale pelo site oficial: **[git-scm.com/downloads](https://git-scm.com/downloads)**
- Para confirmar que funcionou, abra o terminal (PowerShell no Windows, Terminal no Mac/Linux) e rode:

```bash
git --version
```

### 2. Docker Desktop (Passo a Passo do Zero)

#### No Windows (10 ou 11)
1. Baixe o instalador oficial em **[docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/)**.
2. Execute o instalador e mantenha marcada a opção **"Use WSL 2 instead of Hyper-V"** (padrão recomendado).
3. Conclua a instalação e reinicie o computador se o Windows solicitar.
4. Abra o **Docker Desktop** pelo Menu Iniciar.
   - Se aparecer um aviso pedindo atualização do **WSL2** (Kernel do Linux no Windows), abra o **PowerShell como Administrador**, execute o comando abaixo, reinicie o PC e abra o Docker Desktop novamente:
     ```powershell
     wsl --update
     ```
5. Aguarde até que o ícone do Docker no canto inferior direito (bandeja do Windows, perto do relógio) pare de animar e o app mostre **Engine running** (indicador verde).

#### No macOS (Apple Silicon M1/M2/M3/M4 ou Intel)
1. Baixe o **Docker Desktop for Mac** em **[docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/)**, escolhendo a versão correta para o seu chip (*Apple Silicon* ou *Intel*).
2. Abra o arquivo `.dmg`, arraste o ícone do Docker para a pasta **Applications** e execute o Docker Desktop.
3. Aceite as permissões solicitadas e aguarde o status **Engine running** na barra superior.

#### No Linux (Ubuntu / Debian / Fedora)
1. Instale o **Docker Engine** + plugin **Docker Compose** seguindo a documentação oficial para sua distribuição (`docs.docker.com/engine/install/`) ou o Docker Desktop for Linux.
2. Garanta que o serviço esteja ativo e que seu usuário tenha permissão para rodar sem `sudo`:
   ```bash
   sudo systemctl enable --now docker
   sudo usermod -aG docker $USER
   ```
   *(Após o `usermod`, encerre a sessão do sistema e entre novamente para a permissão valer.)*

#### Conferindo se o Docker está pronto
Com o Docker aberto e rodando, execute no terminal:

```bash
docker --version
docker compose version
docker ps
```

Se `docker ps` mostrar uma tabela sem erros (mesmo que vazia, apenas com o cabeçalho `CONTAINER ID ...`), o Docker está pronto para usar.

### 3. Python 3.12+ e `uv`

O backend utiliza Python **3.12 ou 3.13** (`>=3.12,<3.14`) e o gerenciador **`uv`**, que cria o ambiente virtual e instala todas as bibliotecas em segundos.

1. Instale o Python 3.12 ou 3.13 em **[python.org/downloads](https://www.python.org/downloads/)**.
   - **Atenção no Windows:** na primeira tela do instalador, marque obrigatoriamente a caixa **"Add python.exe to PATH"**.
2. Instale o **`uv`**:

**Windows (PowerShell):**
```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

**Linux / macOS (Terminal):**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Feche e abra o terminal novamente e confirme:
```bash
python --version
uv --version
```
*(No Linux/macOS, o comando do Python pode ser `python3 --version`.)*

### 4. Node.js 20+ LTS

Necessário para rodar a interface visual no navegador.

- Baixe e instale a versão **LTS** em **[nodejs.org](https://nodejs.org/)**.
- Confirme no terminal:

```bash
node -v
npm -v
```

---

## Instalação Passo a Passo

> **Dica:** Antes de começar, certifique-se de que o **Docker Desktop está aberto e com status verde**.

### Opção A — Modo Automático em 1 Clique / 1 Comando (Recomendado)

Depois de baixar o projeto (`git clone https://github.com/joaorozadev/work_pass.git`), você **não precisa abrir dois terminais**: o inicializador verifica o Docker, cria o `.env` automaticamente (se ainda não existir), sobe o PostgreSQL, instala dependências na primeira execução, aplica as migrações, sobe Backend + Frontend na mesma janela e abre `http://localhost:5173` no navegador.

- **Windows (duplo clique):** abra a pasta `work_pass` no Explorador de Arquivos e dê duplo clique em **`iniciar_workpass.bat`**.
- **Windows (PowerShell):**
  ```powershell
  .\start.ps1
  ```
- **Linux / macOS (Terminal):**
  ```bash
  chmod +x start.sh
  ./start.sh
  ```

*(Para encerrar tudo, basta pressionar `Ctrl + C` na janela aberta. Opcionalmente, passe `-NoBrowser` no PowerShell ou `--no-browser` no Linux/macOS para não abrir o navegador automaticamente.)*

---

### Opção B — Modo Manual (2 Terminais)

Se preferir controlar cada serviço separadamente (ideal para desenvolvimento/debug):

### Passo 1 — Baixar o projeto e entrar na pasta

```bash
git clone https://github.com/joaorozadev/work_pass.git
cd work_pass
```

### Passo 2 — Criar o arquivo `.env` local

O arquivo `.env` guarda suas configurações locais (e já está protegido no `.gitignore` para nunca ir para o GitHub). Você **não** precisa editar nenhuma chave agora — tudo pode ser preenchido depois na tela **Configurações** pelo navegador.

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS (Terminal):**
```bash
cp .env.example .env
```

### Passo 3 — Subir o banco de dados PostgreSQL no Docker

Na pasta raiz do projeto (`work_pass`), execute:

```bash
docker compose up -d
```

Na primeira vez, o Docker vai baixar a imagem do PostgreSQL 16 (`pgvector/pgvector:pg16`). Quando terminar, confirme com:

```bash
docker ps
```

Você deve ver o container **`workpass_postgres`** com status **`Up ... (healthy)`** na porta `5435`.

### Passo 4 — Instalar dependências do Backend e criar as tabelas

```bash
cd backend
uv sync
uv run alembic upgrade head
```

O comando `alembic upgrade head` cria automaticamente todas as tabelas e colunas necessárias no PostgreSQL sem você precisar escrever nenhum SQL.

### Passo 5 — Instalar dependências do Frontend

Voltando para a pasta raiz e entrando em `frontend`:

**Windows (PowerShell) ou Linux / macOS:**
```bash
cd ../frontend
npm install
```

### Passo 6 — Iniciar Backend e Frontend

Você vai deixar **2 janelas (ou abas) de terminal abertas** enquanto usa o WorkPass:

**Terminal 1 — Iniciar o Backend (API na porta `8000`):**

```bash
# Partindo da pasta raiz work_pass:
cd backend
uv run uvicorn app.main:app --reload
```

> Você pode testar se a API está viva abrindo **`http://127.0.0.1:8000/health`** no navegador (deve retornar `{"status":"ok","database":"connected",...}`). A documentação interativa da API fica em **`http://127.0.0.1:8000/docs`**.

**Terminal 2 — Iniciar o Frontend (Interface na porta `5173`):**

```bash
# Partindo da pasta raiz work_pass:
cd frontend
npm run dev
```

Agora abra o seu navegador e acesse:

**`http://localhost:5173`**

---

## Como Abrir o WorkPass no Dia a Dia

Depois da primeira configuração, sempre que ligar o computador e quiser abrir o sistema:

### Pelo Inicializador Unificado (1 Terminal / Duplo Clique)

1. Abra o **Docker Desktop** e aguarde o motor ficar ativo (indicador verde).
2. No **Windows**, dê duplo clique em **`iniciar_workpass.bat`** (ou rode `.\start.ps1` no PowerShell). No **Linux/macOS**, rode `./start.sh`.
3. O sistema sobe banco, API e interface em uma única janela e abre **`http://localhost:5173`** automaticamente.

*(Para encerrar, pressione `Ctrl + C` nessa janela.)*

### Ou pelo Modo Manual (2 Terminais)

1. Abra o **Docker Desktop** e aguarde o motor ficar ativo (o container `workpass_postgres` já sobe automaticamente, ou você pode garantir com `docker compose up -d` na raiz).
2. No **Terminal 1**, entre em `backend` e rode:
   ```bash
   uv run uvicorn app.main:app --reload
   ```
3. No **Terminal 2**, entre em `frontend` e rode:
   ```bash
   npm run dev
   ```
4. Acesse **`http://localhost:5173`**.

*(Quando terminar de usar, basta pressionar `Ctrl + C` nos dois terminais.)*

---

## Configuração Inicial e Uso em Dupla

Ao abrir o sistema em `http://localhost:5173`, a tela inicial **Visão Geral** mostra o checklist **Primeiros Passos** guiando você etapa por etapa.

### 1. Como gerar suas chaves gratuitas de IA (sem cartão de crédito)

A busca de vagas e o cálculo inicial do **Score ATS** funcionam 100% offline sem chave nenhuma. Você só precisa de uma chave gratuita de IA para adaptar currículos no **Estúdio**, usar o **Otimizador ATS**, gerar o **Preparador de Entrevistas** e classificar e-mails.

#### Google AI Studio (Gemini Free Tier — Recomendado)
1. Acesse **[aistudio.google.com/apikey](https://aistudio.google.com/apikey)** e entre com sua conta Google.
2. Clique em **Create API key** (*Criar chave de API*).
3. Copie a chave gerada.
4. No WorkPass, vá em **Configurações**, cole no campo **Chave da API do Google Gemini** e clique em **Salvar Configurações**.

#### Groq (Fallback Gratuito Ultrarrápido)
1. Acesse **[console.groq.com/keys](https://console.groq.com/keys)** e crie sua conta gratuita.
2. Clique em **Create API Key**, dê um nome (ex.: `workpass`) e copie a chave.
3. No WorkPass, vá em **Configurações**, cole em **Chave da API da Groq** e salve.

> **Dica:** Cadastrar **as duas chaves (Gemini + Groq)** é a melhor prática. Se um modelo gratuito atingir o limite temporário por minuto/dia, o WorkPass alterna automaticamente para o próximo modelo da fila sem interromper seu trabalho.

#### Opção 100% Offline com Ollama (Opcional)
Se preferir rodar IA totalmente sem internet no seu próprio computador:
1. Instale o **[ollama.com](https://ollama.com)**.
2. No terminal, baixe o modelo padrão sugerido:
   ```bash
   ollama pull llama3.1:8b
   ```
3. Mantenha o Ollama rodando em `http://localhost:11434`. O WorkPass o detecta automaticamente nas **Configurações**.

### 2. Como ativar o rastreamento de e-mails IMAP (Opcional)

Se quiser que o WorkPass leia retornos de processos seletivos e atualize seu Kanban automaticamente:

> **Importante:** Nunca coloque a senha normal do seu e-mail. Todos os provedores exigem (ou recomendam) gerar uma **Senha de App** específica de 16 caracteres, que você pode revogar quando quiser.

- **Gmail:**
  1. Acesse **[myaccount.google.com/security](https://myaccount.google.com/security)** e ative a **Verificação em duas etapas** (se ainda não estiver ativa).
  2. Na barra de busca da Conta Google, procure por **Senhas de app** (*App passwords*).
  3. Crie uma senha com o nome `WorkPass` e copie os 16 caracteres gerados.
  4. Em **Configurações** no WorkPass, informe:
     - Servidor IMAP: `imap.gmail.com` | Porta: `993`
     - Seu e-mail e a Senha de App gerada.
- **Outlook / Hotmail:**
  - Servidor IMAP: `outlook.office365.com` | Porta: `993`.
  - Gere uma senha de aplicativo na área de segurança da sua conta Microsoft (observação: algumas contas pessoais da Microsoft passaram a exigir autenticação moderna OAuth2 e podem bloquear IMAP básico; nesse caso, você ainda pode acompanhar normalmente pelo Kanban manual).
- **iCloud:**
  - Acesse **[appleid.apple.com](https://appleid.apple.com)** (com autenticação de dois fatores ativa), entre em **Senhas específicas de apps** e gere uma senha para o WorkPass.
  - Servidor IMAP: `imap.mail.me.com` | Porta: `993`.

Depois de preencher, clique em **Testar Conexão** dentro de **Configurações** para confirmar que o modo somente leitura foi validado com sucesso.

### 3. Como usar em dupla (duas pessoas no mesmo PC) ou múltiplas áreas

O WorkPass suporta múltiplos **Perfis Mestres** independentes no mesmo banco local:

1. **Crie um perfil para cada pessoa (ou para cada área):**
   - Na aba **Perfis**, clique em **Novo Perfil** (ou **Importar Currículo PDF/DOCX**).
   - Dê nomes claros, como `"Ana - Desenvolvedor"` e `"Carlos - Administrativo"`.
   - Use o botão de estrela para escolher qual perfil fica pré-selecionado por padrão.
2. **Compare vagas pelo perfil certo no Radar:**
   - No **Radar de Vagas**, use o seletor de perfil no topo para recalcular/visualizar o **Score ATS** daquela pessoa.
   - Ao clicar em **Salvar no Kanban**, a candidatura já fica vinculada ao perfil ativo naquele momento.
3. **Filtre e acompanhe separado em Minhas Candidaturas:**
   - No Kanban (tanto em **Quadro** quanto em **Lista**), use o filtro **Perfil / Candidato** para enxergar somente os processos de uma pessoa — ou limpe o filtro para ver tudo junto.
   - Ao abrir um card e gerar a **Preparação para Entrevista**, a IA considera automaticamente o perfil vinculado àquela candidatura.
   - Ao clicar em **Exportar CSV**, a planilha inclui a coluna **Perfil** respeitando os filtros selecionados.
4. **Faça backup regular em JSON:**
   - Na tela **Perfis**, clique em **Exportar Backup (JSON)** para baixar o arquivo `workpass-perfis-backup.json` com todos os perfis cadastrados.
   - Caso troquem de computador no futuro, basta usar **Importar Backup (JSON)** para restaurar tudo sem perder os dados (perfis com nomes repetidos são renomeados automaticamente sem sobrescrever nada).

---

## Privacidade, Segurança e Testes Isolados

- **Tudo fica na sua máquina:** vagas, perfis, candidaturas e currículos gerados (`./data/resumes`) são armazenados localmente. O arquivo `.env` e a pasta `data/` estão listados no `.gitignore` para nunca vazarem para o GitHub.
- **Garantia Anti-Alucinação:** no **Estúdio de Currículo** e no **Preparador de Entrevistas**, seu Perfil Mestre é tratado como a única fonte da verdade. O sistema bloqueia métricas inventadas e separa as competências ausentes (*lacunas*) para que você decida conscientemente se possui ou não experiência real antes de incluí-las.
- **E-mail estritamente somente leitura:** o sincronizador IMAP abre a caixa com `imap.select("INBOX", readonly=True)`. Ele **não consegue** marcar e-mails como lidos, responder, mover ou apagar mensagens. Além disso, um pré-filtro local em Python descarta e-mails pessoais, bancários ou promocionais antes mesmo de qualquer envio à IA.
- **Uso estritamente local (`localhost`):** as credenciais padrão de desenvolvimento do banco (`workpass:workpass`) e a ausência de camada de login foram pensadas exclusivamente para execução local em `127.0.0.1`. **Não exponha** as portas `8000` (API) ou `5435` (PostgreSQL) diretamente para redes públicas ou internet sem trocar credenciais e adicionar autenticação/proxy reverso. Consulte também [SECURITY.md](SECURITY.md).
- **Aviso sobre coleta em portais de vagas:** o Radar de Vagas destina-se a uso pessoal e educacional em baixa frequência a partir da sua própria máquina. Cada usuário é responsável por respeitar os Termos de Uso e os limites de requisições dos portais consultados (Gupy, LinkedIn, Indeed, Glassdoor, InHire, Programathor e Vagas.com).

### Rodando os testes automatizados com segurança

Se quiser verificar os testes do sistema após alguma alteração, **nunca** se preocupe com perda dos seus dados reais: os testes usam um segundo banco em memória na porta **`5436`** (`docker-compose.test.yml`), totalmente isolado do seu banco de uso (`5435`).

```bash
# 1. Subir o banco efêmero de testes (porta 5436)
docker compose -f docker-compose.test.yml up -d

# 2. Rodar os testes e o linter do backend
cd backend
uv run pytest -v
uv run ruff check app tests alembic

# 3. Validar tipos e build de produção do frontend
cd ../frontend
npx tsc --noEmit
npm run build
```

---

## Solução de Problemas Comuns (FAQ)

### 1. Erro ao rodar `docker compose up -d` (`Cannot connect to the Docker daemon` ou `error during connect`)
O Docker Desktop ainda não foi iniciado ou está terminando de carregar.
- **Como resolver:** abra o **Docker Desktop**, aguarde o status ficar verde (**Engine running**), confira rodando `docker ps` e só então execute `docker compose up -d` novamente.

### 2. No Windows, o Docker Desktop pede atualização do WSL2 ou não abre
O subsistema Linux do Windows (WSL2) precisa ser atualizado.
- **Como resolver:**
  1. Abra o **PowerShell como Administrador**.
  2. Rode `wsl --update` (se nunca tiver instalado WSL antes, rode `wsl --install`).
  3. Reinicie o computador e abra o Docker Desktop.

### 3. Erro de porta já em uso (`5435`, `8000` ou `5173`)
Já existe outro processo ocupando aquela porta no seu computador.
- **Porta `5435` (PostgreSQL):** verifique com `docker ps` se o container `workpass_postgres` já está de pé. Se estiver, você não precisa subir de novo! Se houver outro container conflitante, pare o container antigo com `docker stop <nome>`.
- **Porta `8000` (Backend) ou `5173` (Frontend):** feche outros terminais antigos que ainda estejam rodando o sistema (`Ctrl + C`). Para descobrir qual processo está usando a porta:
  - Windows (PowerShell): `netstat -ano | findstr :8000`
  - Linux / macOS: `lsof -i :8000`

### 4. Mensagem de limite atingido (`HTTP 429` ou provedor indisponível) ao adaptar currículo
Os planos gratuitos de API (Gemini e Groq) possuem limites de requisições por minuto e por dia.
- **Como resolver:** cadastre **as duas chaves gratuitas (Gemini e Groq)** na tela **Configurações** para o WorkPass alternar automaticamente entre os modelos quando um deles bater o limite, aguarde 1–2 minutos entre gerações intensas ou utilize o **Ollama** localmente.

### 5. Erro de autenticação ao testar o e-mail IMAP (`LOGIN failed` ou `Application-specific password required`)
Você provavelmente digitou a senha comum da sua conta em vez de uma Senha de App, ou a verificação em 2 etapas ainda está desligada.
- **Como resolver:** ative a verificação em 2 etapas na conta de e-mail, gere uma **Senha de App** exclusiva (sem espaços extras) e confirme se o servidor (`imap.gmail.com` / `outlook.office365.com` / `imap.mail.me.com`) e a porta (`993`) estão corretos.

### 6. A interface abre em `http://localhost:5173`, mas mostra aviso de sistema desconectado
O frontend está funcionando, mas o servidor Python do backend não está rodando (ou foi fechado).
- **Como resolver:** abra um terminal na pasta `backend/` e execute `uv run uvicorn app.main:app --reload`. Aguarde aparecer `Application startup complete` e recarregue a página no navegador.

---

## Documentação Técnica

Para detalhes profundos de engenharia, modelagem do banco PostgreSQL 16, contratos da API REST e histórico de evolução do projeto, consulte:

- [PROJECT_ARCHITECTURE.md](PROJECT_ARCHITECTURE.md) — Arquitetura técnica, diagrama de fluxo, schema PostgreSQL e especificações dos motores.
- [roadmap.md](roadmap.md) — Plano incremental de implementação e entregas.
- [AGENTS.md](AGENTS.md) — Diretrizes e regras obrigatórias de integridade, privacidade e banco de dados.

---

## Contribuição e Licença

- **Contribuições:** melhorias, correções e sugestões são bem-vindas! Veja o guia em [CONTRIBUTING.md](CONTRIBUTING.md).
- **Segurança:** para reportar vulnerabilidades com responsabilidade, consulte [SECURITY.md](SECURITY.md).
- **Licença:** distribuído sob a licença **MIT**. Consulte [LICENSE](LICENSE) para mais detalhes.
