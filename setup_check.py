"""
Setup verification and demo runner for br-utm-certidao on Windows.
Run with: python setup_check.py
"""
import subprocess
import sys
import os
from pathlib import Path

BASE = Path(__file__).parent
VENV_PYTHON = BASE / ".venv" / "Scripts" / "python.exe"
GERAR = BASE / "gerar.py"
XML_INPUT = BASE / "inputs" / "output.xml"
OUT_DIR = BASE / "outputs"
LOG_FILE = BASE / "setup_check_result.txt"

lines = []

def log(msg=""):
    print(msg)
    lines.append(msg)

log("=" * 60)
log("  BR-UTM v4 — Setup Check & Demo Runner")
log("=" * 60)
log()

# Check Python venv
log(f"[CHECK] Virtualenv python: {VENV_PYTHON}")
if VENV_PYTHON.exists():
    log("  [OK] Virtualenv found.")
else:
    log("  [FAIL] Virtualenv NOT found. Run:")
    log("    py -3.10 -m venv .venv")
    log("    .venv\\Scripts\\pip install -r requirements.txt")
    LOG_FILE.write_text("\n".join(lines), encoding="utf-8")
    sys.exit(1)

# Check input XML
log(f"[CHECK] Input XML: {XML_INPUT}")
if XML_INPUT.exists():
    log(f"  [OK] Input XML found ({XML_INPUT.stat().st_size} bytes).")
else:
    log("  [FAIL] Input XML NOT found.")
    LOG_FILE.write_text("\n".join(lines), encoding="utf-8")
    sys.exit(2)

# Check LibreOffice
soffice_path = None
candidate_dirs = [
    r"C:\Program Files\LibreOffice\program",
    r"C:\Program Files (x86)\LibreOffice\program",
    r"D:\Program Files\LibreOffice\program",
]
for d in candidate_dirs:
    if Path(d, "soffice.exe").exists():
        soffice_path = d
        break

if soffice_path:
    log(f"[CHECK] LibreOffice: [OK] {soffice_path}")
    os.environ["PATH"] = soffice_path + os.pathsep + os.environ.get("PATH", "")
    use_sem_assinatura = False
else:
    log("[CHECK] LibreOffice: [NOT FOUND] — running in DOCX-only mode (--sem-assinatura)")
    use_sem_assinatura = True

# Check pip packages
log()
log("[CHECK] Installed packages:")
result = subprocess.run(
    [str(VENV_PYTHON), "-m", "pip", "list", "--format=columns"],
    capture_output=True, text=True, encoding="utf-8", errors="replace"
)
for pkg_line in result.stdout.splitlines():
    log(f"  {pkg_line}")

# Run demo
log()
log("[RUN] Executing demo generation...")
log(f"  XML:     {XML_INPUT}")
log(f"  OutDir:  {OUT_DIR}")
log()

OUT_DIR.mkdir(parents=True, exist_ok=True)

cmd = [
    str(VENV_PYTHON), str(GERAR),
    "--xml",        str(XML_INPUT),
    "--uss-nome",   "ICEA USS Sandbox",
    "--uss-id",     "USS-ICEA-001",
    "--ambiente",   "Sandbox",
    "--escopo",     "Planejamento de Voo e Conformidade ASTM F3548-21",
    "--norma-perfil", "ASTM F3548-21 / BR-UTM / Planejamento de voo USS",
    "--out-dir",    str(OUT_DIR),
]
if use_sem_assinatura:
    cmd.append("--sem-assinatura")

proc = subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",
    cwd=str(BASE),
)

log("[STDOUT]")
for l in proc.stdout.splitlines():
    log(f"  {l}")

if proc.stderr:
    log("[STDERR]")
    for l in proc.stderr.splitlines():
        log(f"  {l}")

log()
log(f"[EXIT CODE] {proc.returncode}")
log()

# List generated files
log("[OUTPUT FILES]")
if OUT_DIR.exists():
    files = list(OUT_DIR.iterdir())
    if files:
        for f in sorted(files):
            log(f"  {f.name}  ({f.stat().st_size:,} bytes)")
    else:
        log("  (no files generated)")
else:
    log("  (outputs/ directory does not exist)")

log()
log("=" * 60)
if proc.returncode == 0:
    log("  RESULT: SUCCESS")
else:
    log("  RESULT: FAILED")
log("=" * 60)

LOG_FILE.write_text("\n".join(lines), encoding="utf-8")
print(f"\nLog saved to: {LOG_FILE}")
sys.exit(proc.returncode)

