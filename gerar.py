#!/usr/bin/env python3
"""
gerar.py — Wrapper completo: Certidão + Relatório Técnico + Assinatura Digital

Uso básico:
    python gerar.py --xml inputs/output.xml

Com parâmetros:
    python gerar.py --xml inputs/output.xml --uss-nome "Minha USS" --uss-id "USS-001"

Pular assinatura digital (apenas gerar PDFs):
    python gerar.py --xml inputs/output.xml --sem-assinatura
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml

# Adiciona diretório do projeto ao path
sys.path.insert(0, str(Path(__file__).parent))

from generate_br_utm_certidao_v4 import create_dual_issue  # noqa: E402
from sign_pdf import sign_pdf  # noqa: E402

CONFIG_PATH = Path(__file__).parent / "config.yaml"
BANNER = """
╔══════════════════════════════════════════════════════════╗
║          BR-UTM v4 — Gerador de Certidão USS             ║
║    Relatório Técnico + Certidão + Assinatura Digital     ║
╚══════════════════════════════════════════════════════════╝"""


def load_config() -> dict:
    if CONFIG_PATH.exists():
        return yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    return {}


def main() -> int:
    cfg = load_config()

    ap = argparse.ArgumentParser(
        description="BR-UTM v4 — Gera certidão + relatório técnico + assinatura digital.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("--xml", required=True,
                    help="Caminho para o output.xml do Robot Framework")
    ap.add_argument("--uss-nome",
                    default=cfg.get("uss_nome", "USS não informado"),
                    help="Nome do USS avaliado")
    ap.add_argument("--uss-id",
                    default=cfg.get("uss_id", "USS-001"),
                    help="Identificador único do USS")
    ap.add_argument("--ambiente",
                    default=cfg.get("ambiente", "Sandbox"),
                    help="Ambiente de avaliação (ex: Sandbox, Produção)")
    ap.add_argument("--escopo",
                    default=cfg.get("escopo", "Planejamento de voo USS"),
                    help="Escopo funcional avaliado")
    ap.add_argument("--norma-perfil",
                    default=cfg.get("norma_perfil", "ASTM F3548-21 / Planejamento de voo USS"),
                    help="Norma ou perfil de conformidade")
    ap.add_argument("--verification-base-url",
                    default=cfg.get("verification_base_url", "https://br-utm.gov.br/certidoes"),
                    help="URL base de verificação pública")
    ap.add_argument("--out-dir",
                    default=cfg.get("out_dir", "outputs"),
                    help="Diretório de saída (default: outputs/)")
    ap.add_argument("--sem-assinatura", action="store_true",
                    help="Pular etapa de assinatura digital")
    ap.add_argument("--cert-dir",
                    default=cfg.get("cert_dir", "certs"),
                    help="Diretório dos certificados de assinatura")

    args = ap.parse_args()

    # ── Validações ──────────────────────────────────────────────
    xml_path = Path(args.xml)
    if not xml_path.exists():
        print(f"\nERRO: Arquivo XML não encontrado: {xml_path}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cert_dir = Path(args.cert_dir)

    # ── Banner ──────────────────────────────────────────────────
    print(BANNER)
    print(f"  Arquivo XML:  {xml_path.resolve()}")
    print(f"  USS:          {args.uss_nome}  [{args.uss_id}]")
    print(f"  Ambiente:     {args.ambiente}")
    print(f"  Escopo:       {args.escopo}")
    print(f"  Norma/Perfil: {args.norma_perfil}")
    print(f"  Saída:        {out_dir.resolve()}")
    print()

    # ── Caminhos de saída ────────────────────────────────────────
    stem = xml_path.stem
    cert_docx   = out_dir / f"{stem}_certidao.docx"
    cert_pdf    = out_dir / f"{stem}_certidao.pdf"
    report_docx = out_dir / f"{stem}_relatorio_tecnico.docx"
    report_pdf  = out_dir / f"{stem}_relatorio_tecnico.pdf"
    out_json    = out_dir / f"{stem}_resultado.json"

    # ── Etapa 1: Geração de documentos ──────────────────────────
    print("[ 1/3 ] Gerando documentos DOCX e convertendo para PDF...")
    result = create_dual_issue(
        xml_path=xml_path,
        cert_docx=cert_docx,
        cert_pdf=cert_pdf,
        report_docx=report_docx,
        report_pdf=report_pdf,
        out_json=out_json,
        uss_nome=args.uss_nome,
        uss_id=args.uss_id,
        ambiente=args.ambiente,
        escopo=args.escopo,
        norma_perfil=args.norma_perfil,
        certidao_numero=None,
        verification_base_url=args.verification_base_url,
    )
    print(f"  [OK] Certidão PDF:          {cert_pdf}")
    print(f"  [OK] Relatório Técnico PDF: {report_pdf}")

    # ── Etapa 2: Assinatura digital ─────────────────────────────
    cert_signed_pdf   = out_dir / f"{stem}_certidao_ASSINADA.pdf"
    report_signed_pdf = out_dir / f"{stem}_relatorio_tecnico_ASSINADO.pdf"

    if not args.sem_assinatura:
        print("\n[ 2/3 ] Assinando digitalmente os PDFs (PAdES)...")
        cert_sha   = sign_pdf(cert_pdf, cert_signed_pdf, cert_dir,
                              reason="Certidão Oficial de Conformidade USS — BR-UTM")
        report_sha = sign_pdf(report_pdf, report_signed_pdf, cert_dir,
                              reason="Relatório Técnico de Avaliação USS — BR-UTM")

        result["cert_pdf_assinado"]       = str(cert_signed_pdf)
        result["report_pdf_assinado"]     = str(report_signed_pdf)
        result["cert_sha256_assinado"]    = cert_sha
        result["report_sha256_assinado"]  = report_sha

        # Atualiza JSON com hashes de assinatura
        out_json.write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        print("\n[ 2/3 ] Assinatura digital ignorada (--sem-assinatura).")

    # ── Etapa 3: Resumo ──────────────────────────────────────────
    print("\n[ 3/3 ] ══════════ RESUMO FINAL ══════════")
    print(f"  Certidão nº:       {result['certidao_numero']}")
    print(f"  Código público:    {result['codigo_publico_autenticidade']}")
    print(f"  URL de verificação:{result['verification_url']}")
    print(f"  Resultado final:   {result['resultado_final']}")
    print(f"  Hash XML-fonte:    {result['xml_sha256']}")
    print()
    print(f"  Certidão PDF:             {cert_pdf}")
    print(f"  Relatório Técnico PDF:    {report_pdf}")
    if not args.sem_assinatura:
        print(f"  Certidão ASSINADA:        {cert_signed_pdf}")
        print(f"  Relatório ASSINADO:       {report_signed_pdf}")
        print(f"  SHA-256 certidão assin.:  {result.get('cert_sha256_assinado', '-')}")
        print(f"  SHA-256 relatório assin.: {result.get('report_sha256_assinado', '-')}")
    print(f"  JSON resultado:           {out_json}")
    print("═" * 46)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
