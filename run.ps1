#!/usr/bin/env pwsh
# =============================================================================
#  BR-UTM Certidão — Script de execução para Windows (PowerShell)
#  Uso: .\run.ps1 [-Xml <caminho>] [-SemAssinatura] [-Ajuda]
# =============================================================================

param(
    [string]$Xml          = "inputs\output.xml",
    [string]$UssNome      = "",
    [string]$UssId        = "",
    [string]$Ambiente     = "",
    [string]$Escopo       = "",
    [switch]$SemAssinatura,
    [switch]$Ajuda
)

$BASE = Split-Path -Parent $MyInvocation.MyCommand.Path
$VENV_PYTHON = Join-Path $BASE ".venv\Scripts\python.exe"
$GERAR       = Join-Path $BASE "gerar.py"

if ($Ajuda) {
    Write-Host @"

  BR-UTM v4 — Gerador de Certidão USS (Windows)
  -----------------------------------------------
  Uso:
    .\run.ps1
    .\run.ps1 -Xml inputs\output.xml
    .\run.ps1 -Xml inputs\output.xml -SemAssinatura
    .\run.ps1 -Xml inputs\output.xml -UssNome "ECO-UTM" -UssId "USS-BR-001"

  Parâmetros:
    -Xml            Caminho para o arquivo output.xml do Robot Framework
    -UssNome        Nome do USS (sobrescreve config.yaml)
    -UssId          ID do USS (sobrescreve config.yaml)
    -Ambiente       Ambiente de avaliação (ex: Sandbox, Produção)
    -Escopo         Escopo da avaliação
    -SemAssinatura  Pula a etapa de assinatura digital (não precisa de certs)
    -Ajuda          Exibe esta mensagem

"@
    exit 0
}

# Verifica virtualenv
if (-not (Test-Path $VENV_PYTHON)) {
    Write-Host "[ERRO] Virtualenv não encontrado. Execute primeiro:" -ForegroundColor Red
    Write-Host "  py -3.10 -m venv .venv" -ForegroundColor Yellow
    Write-Host "  .venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

# Resolve caminho do XML (absoluto ou relativo à pasta do script)
$XmlPath = $Xml
if (-not [System.IO.Path]::IsPathRooted($Xml)) {
    $XmlPath = Join-Path $BASE $Xml
}
if (-not (Test-Path $XmlPath)) {
    Write-Host "[ERRO] Arquivo XML não encontrado: $XmlPath" -ForegroundColor Red
    exit 2
}

# Verifica LibreOffice (necessário para conversão DOCX→PDF)
$libreOfficePaths = @(
    "C:\Program Files\LibreOffice\program\soffice.exe",
    "C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    "D:\Program Files\LibreOffice\program\soffice.exe"
)
$sofficePath = $null
foreach ($p in $libreOfficePaths) {
    if (Test-Path $p) { $sofficePath = (Split-Path -Parent $p); break }
}
# Tenta achar via PATH
if (-not $sofficePath) {
    $found = Get-Command soffice -ErrorAction SilentlyContinue
    if ($found) { $sofficePath = Split-Path -Parent $found.Source }
}

if (-not $sofficePath -and -not $SemAssinatura) {
    Write-Host ""
    Write-Host "  [AVISO] LibreOffice não encontrado no sistema." -ForegroundColor Yellow
    Write-Host "  A conversão DOCX→PDF falhará. Opções:" -ForegroundColor Yellow
    Write-Host "    1) Instale o LibreOffice: https://www.libreoffice.org/download/download/" -ForegroundColor Cyan
    Write-Host "    2) Execute com -SemAssinatura para gerar apenas os arquivos DOCX" -ForegroundColor Cyan
    Write-Host ""
    $resp = Read-Host "  Continuar mesmo assim? (s/N)"
    if ($resp -notmatch "^[sS]$") { exit 0 }
} elseif ($sofficePath) {
    # Adiciona LibreOffice ao PATH desta sessão
    $env:PATH = "$sofficePath;$env:PATH"
    Write-Host "[OK] LibreOffice encontrado: $sofficePath" -ForegroundColor Green
}

# Monta argumentos
$args_list = @("--xml", $XmlPath)
if ($UssNome)  { $args_list += @("--uss-nome",  $UssNome)  }
if ($UssId)    { $args_list += @("--uss-id",    $UssId)    }
if ($Ambiente) { $args_list += @("--ambiente",  $Ambiente) }
if ($Escopo)   { $args_list += @("--escopo",    $Escopo)   }
if ($SemAssinatura) { $args_list += "--sem-assinatura" }

# Define diretório de trabalho como base do projeto (para paths relativos do config.yaml)
Push-Location $BASE
try {
    Write-Host ""
    Write-Host "Executando: python gerar.py $($args_list -join ' ')" -ForegroundColor Cyan
    Write-Host ""
    & $VENV_PYTHON $GERAR @args_list
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

if ($exitCode -eq 0) {
    Write-Host ""
    Write-Host "[SUCESSO] Arquivos gerados em: $(Join-Path $BASE 'outputs')" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "[FALHA] O processo terminou com código $exitCode" -ForegroundColor Red
}
exit $exitCode

