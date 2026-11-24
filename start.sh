#!/usr/bin/env bash
# Inicializador unificado do WorkPass para Linux e macOS
# Sobe o PostgreSQL (Docker), garante .env/dependencias/migracoes Alembic
# e inicia Backend (porta 8000) e Frontend (porta 5173) em um unico terminal.

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
ENV_FILE="$ROOT_DIR/.env"
ENV_EXAMPLE="$ROOT_DIR/.env.example"

NO_BROWSER=0
CHECK_ONLY=0

for arg in "$@"; do
  case "$arg" in
    --no-browser) NO_BROWSER=1 ;;
    --check-only) CHECK_ONLY=1 ;;
    -h|--help)
      echo "Uso: ./start.sh [--no-browser] [--check-only]"
      exit 0
      ;;
    *)
      echo "[ERRO] Opcao desconhecida: $arg"
      echo "Uso: ./start.sh [--no-browser] [--check-only]"
      exit 1
      ;;
  esac
done

BACKEND_PID=""
FRONTEND_PID=""

log_step() { printf "\n[WorkPass] %s\n" "$1"; }
log_ok()   { printf "  [OK] %s\n" "$1"; }
log_warn() { printf "  [AVISO] %s\n" "$1"; }
log_fail() { printf "  [ERRO] %s\n" "$1" >&2; }

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    log_fail "Comando '$1' nao encontrado. $2"
    exit 1
  fi
}

port_in_use() {
  local port="$1"
  if command -v lsof >/dev/null 2>&1; then
    lsof -iTCP:"$port" -sTCP:LISTEN -t >/dev/null 2>&1
    return $?
  elif command -v ss >/dev/null 2>&1; then
    ss -tln 2>/dev/null | grep -qE "[:.]${port}[[:space:]]"
    return $?
  fi
  return 1
}

wait_postgres_healthy() {
  local timeout="${1:-45}"
  local elapsed=0
  while [ "$elapsed" -lt "$timeout" ]; do
    local status
    status="$(docker inspect -f '{{.State.Health.Status}}' workpass_postgres 2>/dev/null || true)"
    if [ "$status" = "healthy" ]; then
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  return 1
}

wait_http_ready() {
  local url="$1"
  local timeout="${2:-30}"
  local elapsed=0
  if ! command -v curl >/dev/null 2>&1; then
    sleep 2
    return 0
  fi
  while [ "$elapsed" -lt "$timeout" ]; do
    if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 1
    elapsed=$((elapsed + 1))
  done
  return 1
}

cleanup() {
  if [ -n "$FRONTEND_PID" ] || [ -n "$BACKEND_PID" ]; then
    printf "\n[WorkPass] Encerrando servidores locais...\n"
    if [ -n "$FRONTEND_PID" ] && kill -0 "$FRONTEND_PID" 2>/dev/null; then
      kill "$FRONTEND_PID" 2>/dev/null || true
    fi
    if [ -n "$BACKEND_PID" ] && kill -0 "$BACKEND_PID" 2>/dev/null; then
      kill "$BACKEND_PID" 2>/dev/null || true
    fi
    wait 2>/dev/null || true
    log_ok "Servidores encerrados. O banco PostgreSQL continua salvo no Docker."
  fi
}

trap cleanup INT TERM EXIT

echo "============================================================"
echo "  WorkPass - Inicializador Unificado (Linux / macOS)"
echo "============================================================"

# 1. Pre-requisitos
log_step "Verificando pre-requisitos (Docker, uv, Node.js)..."
require_cmd docker "Instale o Docker Desktop ou Docker Engine conforme o README.md."
require_cmd uv "Instale o uv conforme o README.md (curl -LsSf https://astral.sh/uv/install.sh | sh)."
require_cmd node "Instale o Node.js 20+ LTS em https://nodejs.org/."
require_cmd npm "Instale o Node.js 20+ LTS em https://nodejs.org/."

if ! docker info >/dev/null 2>&1; then
  log_fail "O Docker nao esta em execucao (ou seu usuario nao tem permissao)."
  echo "  Abra o Docker Desktop ou execute 'sudo systemctl start docker' e tente novamente."
  exit 1
fi
log_ok "Docker ativo, uv e Node/npm disponiveis."

# 2. Arquivo .env
log_step "Verificando arquivo de configuracao (.env)..."
if [ ! -f "$ENV_FILE" ]; then
  if [ ! -f "$ENV_EXAMPLE" ]; then
    log_fail "Arquivo .env.example nao encontrado na raiz do projeto."
    exit 1
  fi
  cp "$ENV_EXAMPLE" "$ENV_FILE"
  log_ok "Arquivo .env criado a partir de .env.example."
else
  log_ok "Arquivo .env ja existente preservado."
fi

# 3. Banco PostgreSQL 16 (Docker)
log_step "Subindo banco PostgreSQL 16 (container workpass_postgres na porta 5435)..."
(cd "$ROOT_DIR" && docker compose up -d)
if ! wait_postgres_healthy 45; then
  log_fail "O container workpass_postgres nao ficou saudavel dentro do tempo limite."
  echo "  Execute 'docker logs workpass_postgres' para diagnosticar."
  exit 1
fi
log_ok "PostgreSQL 16 conectado e saudavel (porta 5435)."

# 4. Dependencias Backend + Migracoes Alembic
log_step "Preparando Backend (dependencias e migracoes Alembic)..."
(
  cd "$BACKEND_DIR"
  if [ ! -d ".venv" ]; then
    echo "  Instalando dependencias Python com 'uv sync' (primeira execucao)..."
    uv sync
  fi
  uv run alembic upgrade head
)
log_ok "Backend pronto e esquema do banco atualizado."

# 5. Dependencias Frontend
log_step "Preparando Frontend (React + Vite)..."
if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "  Instalando dependencias JavaScript com 'npm install' (primeira execucao)..."
  (cd "$FRONTEND_DIR" && npm install)
fi
log_ok "Dependencias do frontend verificadas."

if [ "$CHECK_ONLY" -eq 1 ]; then
  log_step "Verificacao concluida com sucesso (--check-only). Nenhum servidor foi iniciado."
  exit 0
fi

# 6. Iniciar Backend e Frontend em um unico terminal
log_step "Iniciando servidores Backend (8000) e Frontend (5173)..."

if port_in_use 8000; then
  log_warn "Porta 8000 ja esta em uso. Reutilizando servidor backend ja ativo."
else
  (cd "$BACKEND_DIR" && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
  BACKEND_PID=$!
fi

if port_in_use 5173; then
  log_warn "Porta 5173 ja esta em uso. Reutilizando servidor frontend ja ativo."
else
  (cd "$FRONTEND_DIR" && npm run dev -- --port 5173) &
  FRONTEND_PID=$!
fi

if wait_http_ready "http://127.0.0.1:8000/health" 35; then
  log_ok "API online em http://127.0.0.1:8000 (docs: http://127.0.0.1:8000/docs)"
else
  log_warn "A API ainda esta inicializando na porta 8000."
fi

if wait_http_ready "http://localhost:5173" 35; then
  log_ok "Interface web pronta em http://localhost:5173"
else
  log_warn "O frontend ainda esta inicializando na porta 5173."
fi

if [ "$NO_BROWSER" -eq 0 ]; then
  if command -v open >/dev/null 2>&1; then
    open "http://localhost:5173" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "http://localhost:5173" >/dev/null 2>&1 || true
  fi
fi

if [ -z "$BACKEND_PID" ] && [ -z "$FRONTEND_PID" ]; then
  echo ""
  echo "WorkPass ja estava em execucao em http://localhost:5173."
  exit 0
fi

echo ""
echo "============================================================"
echo "  WorkPass em execucao! Acesse: http://localhost:5173"
echo "  Pressione Ctrl + C nesta janela para encerrar tudo."
echo "============================================================"

while true; do
  if [ -n "$BACKEND_PID" ] && ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    log_warn "O processo do Backend encerrou inesperadamente."
    break
  fi
  if [ -n "$FRONTEND_PID" ] && ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
    log_warn "O processo do Frontend encerrou inesperadamente."
    break
  fi
  sleep 1
done
