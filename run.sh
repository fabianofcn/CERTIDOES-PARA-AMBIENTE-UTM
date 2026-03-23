#!/usr/bin/env bash
# run.sh — Execução rápida do BR-UTM v4
# Uso: ./run.sh [caminho_xml] [args_extras...]
# Exemplo: ./run.sh inputs/output.xml --uss-nome "Minha USS"
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
VENV="$SCRIPT_DIR/.venv"

if [ ! -f "$VENV/bin/python" ]; then
    echo "ERRO: Ambiente não configurado. Execute primeiro:" >&2
    echo "  cd $SCRIPT_DIR && bash setup.sh" >&2
    exit 1
fi

XML="${1:-inputs/output.xml}"
shift 2>/dev/null || true

cd "$SCRIPT_DIR"
exec "$VENV/bin/python" gerar.py --xml "$XML" "$@"
