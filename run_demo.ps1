#!/usr/bin/env pwsh
# =============================================================================
#  BR-UTM Certidão — Script de DEMONSTRAÇÃO para o ICEA
#  Usa o output.xml já disponível e gera certidão + relatório técnico
#  com assinatura digital PAdES.
# =============================================================================

$BASE        = Split-Path -Parent $MyInvocation.MyCommand.Path
$VENV_PYTHON = Join-Path $BASE ".venv\Scripts\python.exe"
$GERAR       = Join-Path $BASE "gerar.py"
$XML_DEMO    = Join-Path $BASE "inputs\output.xml"

Write-Host ""
Write-Host "╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║     BR-UTM v4 — Demonstração ICEA — Certidão USS            ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# ── Verificações de ambiente ─────────────────────────────────────────────────

if (-not (Test-Path $VENV_PYTHON)) {
    Write-Host "[ERRO] Virtualenv não encontrado em .venv\" -ForegroundColor Red
    Write-Host "  Execute: py -3.10 -m venv .venv" -ForegroundColor Yellow
    Write-Host "  Execute: .venv\Scripts\pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path $XML_DEMO)) {
    Write-Host "[ERRO] Arquivo de demonstração não encontrado: $XML_DEMO" -ForegroundColor Red
    Write-Host "  Coloque um arquivo output.xml do Robot Framework em inputs\" -ForegroundColor Yellow
    exit 2
}

# ── Verifica LibreOffice ──────────────────────────────────────────────────────
$libreOfficePaths = @(
    "C:\Program Files\LibreOffice\program",
    "C:\Program Files (x86)\LibreOffice\program",
    "D:\Program Files\LibreOffice\program"
)
$sofficePath = $null
foreach ($p in $libreOfficePaths) {
    if (Test-Path "$p\soffice.exe") { $sofficePath = $p; break }
}
if (-not $sofficePath) {
    $found = Get-Command soffice -ErrorAction SilentlyContinue
    if ($found) { $sofficePath = Split-Path -Parent $found.Source }
}

$usarSemAssinatura = $false
if ($sofficePath) {
    $env:PATH = "$sofficePath;$env:PATH"
    Write-Host "[OK] LibreOffice: $sofficePath" -ForegroundColor Green
} else {
    Write-Host "[AVISO] LibreOffice não instalado." -ForegroundColor Yellow
    Write-Host "  → Modo DOCX-only ativado (sem conversão PDF, sem assinatura digital)" -ForegroundColor Yellow
    Write-Host "  → Para habilitar PDF/Assinatura: https://www.libreoffice.org/download/download/" -ForegroundColor Cyan
    Write-Host ""
    $usarSemAssinatura = $true
}

# ── Execução ──────────────────────────────────────────────────────────────────
Write-Host ""
Write-Host "[INFO] Arquivo XML: $XML_DEMO" -ForegroundColor White
Write-Host "[INFO] Saída:       $(Join-Path $BASE 'outputs')" -ForegroundColor White
Write-Host ""

$args_demo = @(
    "--xml",       $XML_DEMO,
    "--uss-nome",  "ICEA USS Sandbox",
    "--uss-id",    "USS-ICEA-001",
    "--ambiente",  "Sandbox",
    "--escopo",    "Planejamento de Voo e Conformidade ASTM F3548-21",
    "--norma-perfil", "ASTM F3548-21 / BR-UTM / Planejamento de voo USS",
    "--out-dir",   (Join-Path $BASE "outputs")
)

if ($usarSemAssinatura) {
    $args_demo += "--sem-assinatura"
}

Push-Location $BASE
try {
    & $VENV_PYTHON $GERAR @args_demo
    $exitCode = $LASTEXITCODE
} finally {
    Pop-Location
}

Write-Host ""
if ($exitCode -eq 0) {
    Write-Host "╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Green
    Write-Host "║  [SUCESSO] Demonstração concluída!                          ║" -ForegroundColor Green
    Write-Host "╠══════════════════════════════════════════════════════════════╣" -ForegroundColor Green
    Write-Host "║  Arquivos gerados em:                                        ║" -ForegroundColor Green
    $outDir = Join-Path $BASE "outputs"
    if (Test-Path $outDir) {
        Get-ChildItem $outDir | ForEach-Object {
            $name = $_.Name.PadRight(50)
            Write-Host "║    $name  ║" -ForegroundColor Green
        }
    }
    Write-Host "╚══════════════════════════════════════════════════════════════╝" -ForegroundColor Green
} else {
    Write-Host "╔══════════════════════════════════════════════════════════════╗" -ForegroundColor Red
    Write-Host "║  [FALHA] A demonstração terminou com erros (código $exitCode)  ║" -ForegroundColor Red
    Write-Host "╚══════════════════════════════════════════════════════════════╝" -ForegroundColor Red
}

exit $exitCode

