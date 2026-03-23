#!/usr/bin/env bash
# setup.sh — Configura o ambiente de execução do BR-UTM v4
set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║       BR-UTM v4 — Configuração do Ambiente              ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo "  Diretório: $PROJECT_DIR"
echo ""

# ── Verificar Python ────────────────────────────────────────────
PYTHON=""
for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" &>/dev/null; then
        PYTHON="$candidate"
        break
    fi
done

if [ -z "$PYTHON" ]; then
    echo "ERRO: Python 3 não encontrado. Instale python3." >&2
    exit 1
fi

PY_VER=$($PYTHON --version 2>&1)
echo "  Python encontrado: $PYTHON ($PY_VER)"

# ── Verificar LibreOffice ────────────────────────────────────────
if command -v soffice &>/dev/null; then
    LO_VER=$(soffice --version 2>/dev/null | head -1 || echo "versão desconhecida")
    echo "  LibreOffice: OK  ($LO_VER)"
else
    echo ""
    echo "  AVISO: LibreOffice não encontrado."
    echo "  Instalando libreoffice-writer..."
    if command -v apt-get &>/dev/null; then
        sudo apt-get install -y --no-install-recommends libreoffice-writer 2>&1 | tail -5
    elif command -v dnf &>/dev/null; then
        sudo dnf install -y libreoffice-writer 2>&1 | tail -5
    else
        echo "  ERRO: Instale o LibreOffice manualmente e tente novamente." >&2
        exit 1
    fi
fi

# ── Criar ambiente virtual ───────────────────────────────────────
VENV="$PROJECT_DIR/.venv"
if [ ! -d "$VENV" ]; then
    echo ""
    echo "  Criando ambiente virtual Python..."
    $PYTHON -m venv "$VENV"
fi

# ── Instalar dependências ────────────────────────────────────────
echo ""
echo "  Instalando dependências Python..."
"$VENV/bin/pip" install --upgrade pip -q
"$VENV/bin/pip" install -r "$PROJECT_DIR/requirements.txt"

# ── Criar diretórios necessários ─────────────────────────────────
mkdir -p "$PROJECT_DIR/inputs" "$PROJECT_DIR/outputs" "$PROJECT_DIR/certs"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║              Ambiente configurado com sucesso!           ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "  Para gerar certidão e relatório técnico:"
echo "  .venv/bin/python gerar.py --xml inputs/output.xml"
echo ""
echo "  Ou use o script de execução rápida:"
echo "  ./run.sh inputs/output.xml"
echo ""
