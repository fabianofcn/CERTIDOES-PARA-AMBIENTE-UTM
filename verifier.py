#!/usr/bin/env python3
"""
verifier.py — Servidor Flask de verificação de certidões BR-UTM (Zona UTM).

Endpoints:
    GET /verificar?certidao=<numero>&codigo=<codigo_publico>
        Verifica se a certidão existe e se o código público confere.
        Retorna JSON com resultado: válida, inválida ou não encontrada.

    GET /status/<cert_number>
        Retorna o status completo de uma certidão, incluindo dados de reprovação
        quando resultado_final == REPROVADO.

    GET /certidoes
        Lista as últimas 20 certidões registradas (uso administrativo).

Uso:
    python verifier.py                      # porta 5000 (desenvolvimento)
    python verifier.py --port 8080          # outra porta
    python verifier.py --host 0.0.0.0       # acessível na rede
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from flask import Flask, jsonify, request

sys.path.insert(0, str(Path(__file__).parent))
from db_reporter import DB_PATH, get_certidao, list_certidoes

app = Flask(__name__)
app.config["JSON_ENSURE_ASCII"] = False


# ── /verificar ─────────────────────────────────────────────────────────────

@app.get("/verificar")
def verificar():
    """
    Verifica autenticidade de uma certidão.

    Query params:
        certidao  — número da certidão (ex: BR-UTM-CERT-20260406-123456)
        codigo    — código público de autenticidade (ex: BRU-AABBCC-DDEEFF-112233)

    Retorna:
        200  { valida: true,  certidao: {...} }
        200  { valida: false, motivo: "código inválido" }
        404  { valida: false, motivo: "certidão não encontrada" }
        400  { erro: "parâmetro obrigatório: certidao" }
    """
    cert_number = (request.args.get("certidao") or "").strip()
    public_code = (request.args.get("codigo") or "").strip()

    if not cert_number:
        return jsonify({"erro": "parâmetro obrigatório: certidao"}), 400

    record = get_certidao(cert_number=cert_number)
    if record is None:
        return jsonify({"valida": False, "motivo": "certidão não encontrada"}), 404

    if public_code and record["public_code"] != public_code:
        return jsonify({
            "valida": False,
            "motivo": "código de autenticidade não confere com o registrado",
            "cert_number": cert_number,
        }), 200

    return jsonify({
        "valida": True,
        "certidao": {
            "numero":          record["cert_number"],
            "codigo_publico":  record["public_code"],
            "uss_nome":        record["uss_nome"],
            "uss_id":          record["uss_id"],
            "resultado_final": record["resultado"],
            "emitido_em":      record["emitido_em"],
            "exec_uuid":       record["exec_uuid"],
        },
    }), 200


# ── /status/<cert_number> ──────────────────────────────────────────────────

@app.get("/status/<path:cert_number>")
def status(cert_number: str):
    """
    Retorna o status completo de uma certidão.
    Para certidões REPROVADAS, inclui o campo `reprovacao` com dados da notificação.
    """
    record = get_certidao(cert_number=cert_number.strip())
    if record is None:
        return jsonify({"erro": "certidão não encontrada", "cert_number": cert_number}), 404

    payload = {
        "cert_number":    record["cert_number"],
        "public_code":    record["public_code"],
        "uss_nome":       record["uss_nome"],
        "uss_id":         record["uss_id"],
        "resultado_final": record["resultado"],
        "emitido_em":     record["emitido_em"],
        "exec_uuid":      record["exec_uuid"],
        "hashes": {
            "xml_fonte":              record["xml_sha256"],
            "certidao_pdf_assinada":  record["cert_sha256"],
            "relatorio_pdf_assinado": record["report_sha256"],
        },
    }

    if record["resultado"] == "REPROVADO":
        try:
            import sqlite3
            with sqlite3.connect(DB_PATH) as conn:
                conn.row_factory = sqlite3.Row
                row = conn.execute(
                    "SELECT * FROM reprovacoes WHERE exec_uuid=?", (record["exec_uuid"],)
                ).fetchone()
                if row:
                    payload["reprovacao"] = dict(row)
        except Exception:
            pass

    return jsonify(payload), 200


# ── /certidoes (admin) ────────────────────────────────────────────────────

@app.get("/certidoes")
def listar_certidoes():
    """Lista as últimas 20 certidões registradas."""
    rows = list_certidoes(limit=20)
    return jsonify({"total": len(rows), "certidoes": rows}), 200


# ── Main ──────────────────────────────────────────────────────────────────

def main() -> int:
    ap = argparse.ArgumentParser(
        description="BR-UTM Zona UTM — Servidor de verificação de certidões."
    )
    ap.add_argument("--host",  default="127.0.0.1", help="Endereço de escuta (default: 127.0.0.1)")
    ap.add_argument("--port",  default=5000, type=int, help="Porta TCP (default: 5000)")
    ap.add_argument("--debug", action="store_true", help="Modo debug Flask")
    args = ap.parse_args()

    print(f"\n  BR-UTM Verifier  —  ouvindo em http://{args.host}:{args.port}")
    print(f"  Banco de dados   :  {DB_PATH}")
    print(f"  Endpoints:\n"
          f"    GET /verificar?certidao=<num>&codigo=<cod>\n"
          f"    GET /status/<cert_number>\n"
          f"    GET /certidoes\n")

    app.run(host=args.host, port=args.port, debug=args.debug)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
