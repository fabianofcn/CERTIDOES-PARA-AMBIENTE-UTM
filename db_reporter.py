#!/usr/bin/env python3
"""
db_reporter.py — Persistência SQLite para certidões BR-UTM.

Cria e gerencia a tabela `certidoes` em outputs/certidoes.db.
Thread-safe via isolation_level padrão do sqlite3.

Uso direto (consulta via CLI):
    python db_reporter.py --list
    python db_reporter.py --cert BR-UTM-CERT-20260406-123456
    python db_reporter.py --codigo BRU-AABBCC-DDEEFF-112233
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Localização padrão do banco — relativo ao diretório do projeto
_PROJECT_ROOT = Path(__file__).parent
DB_PATH = _PROJECT_ROOT / "outputs" / "certidoes.db"

# DDL da tabela principal
_DDL = """
CREATE TABLE IF NOT EXISTS certidoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    exec_uuid       TEXT    NOT NULL UNIQUE,
    cert_number     TEXT    NOT NULL,
    public_code     TEXT    NOT NULL,
    uss_nome        TEXT,
    uss_id          TEXT,
    resultado       TEXT    NOT NULL,
    xml_sha256      TEXT,
    cert_sha256     TEXT,
    report_sha256   TEXT,
    emitido_em      TEXT    NOT NULL,
    manifesto_path  TEXT,
    xml2_path       TEXT
);
"""

# DDL da tabela de notificações de reprovação
_DDL_REPROVACAO = """
CREATE TABLE IF NOT EXISTS reprovacoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    exec_uuid       TEXT    NOT NULL UNIQUE,
    cert_number     TEXT    NOT NULL,
    uss_nome        TEXT,
    uss_id          TEXT,
    emitido_em      TEXT    NOT NULL,
    testes_falhos   INTEGER NOT NULL DEFAULT 0,
    notificacao_path TEXT
);
"""


def init_db(db_path: Path = DB_PATH) -> None:
    """Cria o banco e as tabelas se não existirem."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(_DDL)
        conn.execute(_DDL_REPROVACAO)
        conn.commit()


def register_certidao(
    exec_uuid: str,
    cert_number: str,
    public_code: str,
    uss_nome: str,
    uss_id: str,
    resultado: str,
    xml_sha256: str,
    cert_sha256: Optional[str] = None,
    report_sha256: Optional[str] = None,
    manifesto_path: Optional[str] = None,
    xml2_path: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> int:
    """Registra uma certidão no banco. Retorna o rowid inserido (0 se duplicata)."""
    init_db(db_path)
    emitido_em = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO certidoes
                (exec_uuid, cert_number, public_code, uss_nome, uss_id,
                 resultado, xml_sha256, cert_sha256, report_sha256,
                 emitido_em, manifesto_path, xml2_path)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (exec_uuid, cert_number, public_code, uss_nome, uss_id,
             resultado, xml_sha256, cert_sha256, report_sha256,
             emitido_em, manifesto_path, xml2_path),
        )
        conn.commit()
        return cur.lastrowid or 0


def register_reprovacao(
    exec_uuid: str,
    cert_number: str,
    uss_nome: str,
    uss_id: str,
    testes_falhos: int,
    notificacao_path: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> int:
    """Registra o evento de reprovação formal. Retorna rowid (0 se duplicata)."""
    init_db(db_path)
    emitido_em = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT OR IGNORE INTO reprovacoes
                (exec_uuid, cert_number, uss_nome, uss_id,
                 emitido_em, testes_falhos, notificacao_path)
            VALUES (?,?,?,?,?,?,?)
            """,
            (exec_uuid, cert_number, uss_nome, uss_id,
             emitido_em, testes_falhos, notificacao_path),
        )
        conn.commit()
        return cur.lastrowid or 0


def get_certidao(
    cert_number: Optional[str] = None,
    public_code: Optional[str] = None,
    exec_uuid: Optional[str] = None,
    db_path: Path = DB_PATH,
) -> Optional[dict]:
    """Busca uma certidão por número, código público ou UUID. Retorna dict ou None."""
    if not db_path.exists():
        return None
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        if cert_number:
            row = conn.execute(
                "SELECT * FROM certidoes WHERE cert_number=?", (cert_number,)
            ).fetchone()
        elif public_code:
            row = conn.execute(
                "SELECT * FROM certidoes WHERE public_code=?", (public_code,)
            ).fetchone()
        elif exec_uuid:
            row = conn.execute(
                "SELECT * FROM certidoes WHERE exec_uuid=?", (exec_uuid,)
            ).fetchone()
        else:
            return None
        return dict(row) if row else None


def list_certidoes(limit: int = 20, db_path: Path = DB_PATH) -> list[dict]:
    """Retorna as últimas `limit` certidões registradas (mais recentes primeiro)."""
    if not db_path.exists():
        return []
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT * FROM certidoes ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]


# ── CLI de consulta ────────────────────────────────────────────────────────

def _cli() -> int:
    ap = argparse.ArgumentParser(description="Consulta o banco SQLite de certidões BR-UTM.")
    grp = ap.add_mutually_exclusive_group(required=True)
    grp.add_argument("--list", action="store_true", help="Lista as últimas certidões")
    grp.add_argument("--cert", metavar="NUMERO", help="Busca por número de certidão")
    grp.add_argument("--codigo", metavar="CODIGO", help="Busca por código público")
    grp.add_argument("--uuid", metavar="UUID", help="Busca por UUID de execução")
    args = ap.parse_args()

    if args.list:
        rows = list_certidoes()
        if not rows:
            print("Nenhuma certidão registrada no banco.")
            return 0
        print(f"\n{'#':<4} {'Resultado':<12} {'Certidão':<30} {'USS':<25} {'Emitido em'}")
        print("-" * 95)
        for r in rows:
            print(f"{r['id']:<4} {r['resultado']:<12} {r['cert_number']:<30} "
                  f"{(r['uss_nome'] or ''):<25} {r['emitido_em']}")
        return 0

    result = get_certidao(
        cert_number=args.cert,
        public_code=args.codigo,
        exec_uuid=args.uuid,
    )
    if result is None:
        print("Certidão não encontrada.")
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_cli())
