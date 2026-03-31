# run_crypto_demo.ps1 - Launcher for the cryptographic demonstration
# Usage:
#   .\run_crypto_demo.ps1              -> runs full demo (6 steps, with pauses)
#   .\run_crypto_demo.ps1 -Tamper      -> same but simulates file tampering
#   .\run_crypto_demo.ps1 -NoPause     -> no ENTER prompts between steps
#   .\run_crypto_demo.ps1 -FromStep 3  -> start from step 3

param(
    [switch]$Tamper,
    [switch]$NoPause,
    [int]$FromStep = 1
)

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Python    = Join-Path $ScriptDir ".venv\Scripts\python.exe"
$Demo      = Join-Path $ScriptDir "crypto_demo.py"
$XmlInput  = Join-Path $ScriptDir "inputs\output.xml"

# Fallback to system python if venv not found
if (-not (Test-Path $Python)) {
    $Python = "python"
    Write-Host "[AVISO] .venv nao encontrado, usando python do sistema." -ForegroundColor Yellow
}

if (-not (Test-Path $XmlInput)) {
    Write-Host "[ERRO] Arquivo XML de entrada nao encontrado: $XmlInput" -ForegroundColor Red
    Write-Host "       Coloque o arquivo output.xml do Robot Framework em inputs\" -ForegroundColor Red
    exit 1
}

$Args = @("--xml", $XmlInput, "--from-step", $FromStep)

if ($Tamper)  { $Args += "--tamper"   }
if ($NoPause) { $Args += "--no-pause" }

Write-Host ""
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host "  BR-UTM Crypto Demo" -ForegroundColor White
Write-Host "  Demonstracao assinatura digital RSA" -ForegroundColor Gray
Write-Host "================================================================" -ForegroundColor Cyan
Write-Host ""

& $Python $Demo @Args

Write-Host ""
if ($LASTEXITCODE -eq 0) {
    Write-Host "[OK] Demo concluida com sucesso." -ForegroundColor Green
} else {
    Write-Host "[AVISO] Demo concluida com resultado esperado (adulteracao detectada ou erro)." -ForegroundColor Yellow
}

