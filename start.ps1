<#
.SYNOPSIS
    Inicializador unificado do WorkPass (Docker PostgreSQL + Backend FastAPI + Frontend React).

.DESCRIPTION
    Sobe o container PostgreSQL (Docker), garante .env/dependencias/migracoes Alembic
    e inicia Backend (porta 8000) e Frontend (porta 5173) em um unico terminal.
    O fluxo manual em dois terminais continua funcionando normalmente.

.PARAMETER NoBrowser
    Nao abre automaticamente http://localhost:5173 no navegador ao finalizar a inicializacao.

.PARAMETER CheckOnly
    Valida pre-requisitos, Docker, .env, dependencias e migracoes sem iniciar os servidores.
#>
param(
    [switch]$NoBrowser,
    [switch]$CheckOnly
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

try {
    [Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch {
    # Mantem encoding padrao se executado em host sem console interativo
}

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$EnvFile = Join-Path $RootDir ".env"
$EnvExampleFile = Join-Path $RootDir ".env.example"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "[WorkPass] $Message" -ForegroundColor Cyan
}

function Write-Ok([string]$Message) {
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Write-Warn([string]$Message) {
    Write-Host "  [AVISO] $Message" -ForegroundColor Yellow
}

function Write-Fail([string]$Message) {
    Write-Host "  [ERRO] $Message" -ForegroundColor Red
}

function Test-LocalPort([int]$Port) {
    $targets = @(
        @{ Addr = [System.Net.IPAddress]::Loopback; Family = [System.Net.Sockets.AddressFamily]::InterNetwork },
        @{ Addr = [System.Net.IPAddress]::IPv6Loopback; Family = [System.Net.Sockets.AddressFamily]::InterNetworkV6 }
    )
    foreach ($target in $targets) {
        $client = $null
        try {
            $client = New-Object System.Net.Sockets.TcpClient($target.Family)
            $async = $client.BeginConnect($target.Addr, $Port, $null, $null)
            if ($async.AsyncWaitHandle.WaitOne(250, $false)) {
                $client.EndConnect($async)
                return $true
            }
        } catch {
            # Porta fechada neste endereco
        } finally {
            if ($null -ne $client) {
                $client.Dispose()
            }
        }
    }
    return $false
}

function Assert-Command([string]$CommandName, [string]$HelpMessage) {
    $cmd = Get-Command $CommandName -ErrorAction SilentlyContinue
    if (-not $cmd) {
        Write-Fail "Comando '$CommandName' nao encontrado. $HelpMessage"
        exit 1
    }
    return $cmd.Source
}

function Wait-PostgresHealthy([int]$TimeoutSeconds = 45) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $status = (& docker inspect -f "{{.State.Health.Status}}" workpass_postgres 2>$null)
        if ($LASTEXITCODE -eq 0 -and $status -and $status.Trim() -eq "healthy") {
            return $true
        }
        Start-Sleep -Seconds 2
    }
    return $false
}

function Wait-HttpReady([string]$Url, [int]$TimeoutSeconds = 30) {
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $resp = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($resp.StatusCode -ge 200 -and $resp.StatusCode -lt 500) {
                return $true
            }
        } catch {
            # Aguarda servidor subir
        }
        Start-Sleep -Seconds 1
    }
    return $false
}

function Stop-ProcessTree([System.Diagnostics.Process]$Proc) {
    if ($null -eq $Proc) {
        return
    }
    try {
        if (-not $Proc.HasExited) {
            & taskkill.exe /PID $Proc.Id /T /F 2>$null | Out-Null
        }
    } catch {
        # Processo ja encerrado
    }
}

Write-Host "============================================================" -ForegroundColor DarkCyan
Write-Host "  WorkPass - Inicializador Unificado (Local-First)" -ForegroundColor White
Write-Host "============================================================" -ForegroundColor DarkCyan

# 1. Pre-requisitos
Write-Step "Verificando pre-requisitos (Docker, uv, Node.js)..."
$dockerPath = Assert-Command "docker" "Instale o Docker Desktop em https://www.docker.com/products/docker-desktop/"
$uvPath = Assert-Command "uv" "Instale o uv conforme o README.md (irm https://astral.sh/uv/install.ps1 | iex)."
Assert-Command "node" "Instale o Node.js 20+ LTS em https://nodejs.org/" | Out-Null
$npmCmd = Get-Command "npm.cmd" -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    $npmCmd = Get-Command "npm" -ErrorAction SilentlyContinue
}
if (-not $npmCmd) {
    Write-Fail "Comando 'npm' nao encontrado. Instale o Node.js 20+ LTS em https://nodejs.org/"
    exit 1
}

& $dockerPath info 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Fail "O Docker Desktop parece estar fechado ou ainda inicializando."
    Write-Host "  Abra o Docker Desktop, aguarde o status ficar verde (Engine running) e execute novamente." -ForegroundColor Yellow
    exit 1
}
Write-Ok "Docker ativo, uv e Node/npm disponiveis."

# 2. Arquivo .env
Write-Step "Verificando arquivo de configuracao (.env)..."
if (-not (Test-Path $EnvFile)) {
    if (-not (Test-Path $EnvExampleFile)) {
        Write-Fail "Arquivo .env.example nao encontrado na raiz do projeto."
        exit 1
    }
    Copy-Item -Path $EnvExampleFile -Destination $EnvFile
    Write-Ok "Arquivo .env criado a partir de .env.example (suas chaves podem ser configuradas pela tela Configuracoes)."
} else {
    Write-Ok "Arquivo .env ja existente preservado."
}

# 3. Banco PostgreSQL 16 (Docker)
Write-Step "Subindo banco PostgreSQL 16 (container workpass_postgres na porta 5435)..."
Push-Location $RootDir
try {
    & $dockerPath compose up -d
    if ($LASTEXITCODE -ne 0) {
        Write-Fail "Falha ao executar 'docker compose up -d'."
        exit $LASTEXITCODE
    }
} finally {
    Pop-Location
}

if (-not (Wait-PostgresHealthy -TimeoutSeconds 45)) {
    Write-Fail "O container workpass_postgres nao ficou saudavel dentro do tempo limite."
    Write-Host "  Execute 'docker logs workpass_postgres' para diagnosticar." -ForegroundColor Yellow
    exit 1
}
Write-Ok "PostgreSQL 16 conectado e saudavel (porta 5435)."

# 4. Dependencias Backend + Migracoes Alembic
Write-Step "Preparando Backend (dependencias e migracoes Alembic)..."
Push-Location $BackendDir
try {
    $venvDir = Join-Path $BackendDir ".venv"
    if (-not (Test-Path $venvDir)) {
        Write-Host "  Instalando dependencias Python com 'uv sync' (primeira execucao)..." -ForegroundColor Gray
        & $uvPath sync
        if ($LASTEXITCODE -ne 0) {
            Write-Fail "Falha ao instalar dependencias do backend ('uv sync')."
            exit $LASTEXITCODE
        }
    }
    & $uvPath run alembic upgrade head
    if ($LASTEXITCODE -ne 0) {
        Write-Fail "Falha ao aplicar migracoes do banco ('uv run alembic upgrade head')."
        exit $LASTEXITCODE
    }
    Write-Ok "Backend pronto e esquema do banco atualizado."
} finally {
    Pop-Location
}

# 5. Dependencias Frontend
Write-Step "Preparando Frontend (React + Vite)..."
$nodeModulesDir = Join-Path $FrontendDir "node_modules"
if (-not (Test-Path $nodeModulesDir)) {
    Push-Location $FrontendDir
    try {
        Write-Host "  Instalando dependencias JavaScript com 'npm install' (primeira execucao)..." -ForegroundColor Gray
        & $npmCmd.Source install
        if ($LASTEXITCODE -ne 0) {
            Write-Fail "Falha ao instalar dependencias do frontend ('npm install')."
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}
Write-Ok "Dependencias do frontend verificadas."

if ($CheckOnly) {
    Write-Step "Verificacao concluida com sucesso (-CheckOnly). Nenhum servidor foi iniciado."
    exit 0
}

# 6. Iniciar Backend e Frontend em um unico terminal
$backendProc = $null
$frontendProc = $null

try {
    Write-Step "Iniciando servidores Backend (8000) e Frontend (5173)..."

    if (Test-LocalPort 8000) {
        Write-Warn "Porta 8000 ja esta em uso. Reutilizando servidor backend ja ativo."
    } else {
        $backendProc = Start-Process `
            -FilePath $uvPath `
            -ArgumentList @("run", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000", "--reload") `
            -WorkingDirectory $BackendDir `
            -NoNewWindow `
            -PassThru
    }

    if (Test-LocalPort 5173) {
        Write-Warn "Porta 5173 ja esta em uso. Reutilizando servidor frontend ja ativo."
    } else {
        $frontendProc = Start-Process `
            -FilePath $npmCmd.Source `
            -ArgumentList @("run", "dev", "--", "--port", "5173") `
            -WorkingDirectory $FrontendDir `
            -NoNewWindow `
            -PassThru
    }

    if (Wait-HttpReady -Url "http://127.0.0.1:8000/health" -TimeoutSeconds 35) {
        Write-Ok "API online em http://127.0.0.1:8000 (docs: http://127.0.0.1:8000/docs)"
    } else {
        Write-Warn "A API ainda esta inicializando na porta 8000. Confira os logs acima se demorar."
    }

    if (Wait-HttpReady -Url "http://localhost:5173" -TimeoutSeconds 35) {
        Write-Ok "Interface web pronta em http://localhost:5173"
    } else {
        Write-Warn "O frontend ainda esta inicializando na porta 5173."
    }

    if (-not $NoBrowser) {
        Start-Process "http://localhost:5173"
    }

    if ($null -eq $backendProc -and $null -eq $frontendProc) {
        Write-Host ""
        Write-Host "WorkPass ja estava em execucao em http://localhost:5173." -ForegroundColor Green
        exit 0
    }

    Write-Host ""
    Write-Host "============================================================" -ForegroundColor Green
    Write-Host "  WorkPass em execucao! Acesse: http://localhost:5173" -ForegroundColor White
    Write-Host "  Pressione Ctrl + C nesta janela para encerrar tudo." -ForegroundColor Gray
    Write-Host "============================================================" -ForegroundColor Green

    while ($true) {
        if ($null -ne $backendProc -and $backendProc.HasExited) {
            $backendProc.Refresh()
            Write-Warn "O processo do Backend encerrou inesperadamente (codigo $($backendProc.ExitCode))."
            break
        }
        if ($null -ne $frontendProc -and $frontendProc.HasExited) {
            $frontendProc.Refresh()
            Write-Warn "O processo do Frontend encerrou inesperadamente (codigo $($frontendProc.ExitCode))."
            break
        }
        Start-Sleep -Milliseconds 500
    }
} finally {
    if ($null -ne $backendProc -or $null -ne $frontendProc) {
        Write-Host ""
        Write-Host "[WorkPass] Encerrando servidores locais..." -ForegroundColor Yellow
        Stop-ProcessTree $frontendProc
        Stop-ProcessTree $backendProc
        Write-Ok "Servidores encerrados. O banco PostgreSQL continua salvo no Docker."
    }
}
