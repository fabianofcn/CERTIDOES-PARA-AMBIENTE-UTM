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
import uuid
from datetime import datetime, timezone
from pathlib import Path

import yaml
from cryptography.hazmat.primitives import hashes as crypto_hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding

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


# ── Helpers: manifesto e portal ──────────────────────────────────────────────

def _build_manifesto(execution_uuid: str, result: dict, uss_nome: str, uss_id: str) -> dict:
    """Monta o manifesto de rastreabilidade da execução."""
    return {
        "schema_version": "1.0",
        "execution_uuid": execution_uuid,
        "emitido_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z",
        "uss_id": uss_id,
        "uss_nome": uss_nome,
        "certidao_numero": result["certidao_numero"],
        "codigo_publico_autenticidade": result["codigo_publico_autenticidade"],
        "resultado_final": result["resultado_final"],
        "verification_url": result["verification_url"],
        "hashes": {
            "xml_fonte": result["xml_sha256"],
            "certidao_pdf_assinada": result.get("cert_sha256_assinado"),
            "relatorio_pdf_assinado": result.get("report_sha256_assinado"),
        },
    }


def _sign_manifesto(manifesto: dict, key_path: Path) -> dict:
    """Assina criptograficamente o manifesto com RSA-PKCS1v15-SHA256."""
    payload = json.dumps(
        {k: v for k, v in manifesto.items() if k != "assinatura_manifesto"},
        ensure_ascii=False,
        sort_keys=True,
    ).encode("utf-8")
    key = serialization.load_pem_private_key(key_path.read_bytes(), password=None)
    sig = key.sign(payload, asym_padding.PKCS1v15(), crypto_hashes.SHA256())
    manifesto["assinatura_manifesto"] = {
        "algoritmo": "RSA-PKCS1v15-SHA256",
        "assinatura_hex": sig.hex(),
    }
    return manifesto


def _register_portal(portal_url: str, manifesto: dict) -> bool:
    """Registra o manifesto na API do portal BR-UTM. Falha não é crítica."""
    try:
        import requests
        resp = requests.post(
            f"{portal_url.rstrip('/')}/api/v1/certidoes/registrar",
            json=manifesto,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json() if resp.content else {}
        print(f"  [OK]  Portal confirmou registro: {data.get('message', 'OK')}")
        return True
    except Exception as exc:
        print(f"  [AVISO] Registro no portal falhou (não crítico): {exc}", file=sys.stderr)
        return False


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
    ap.add_argument("--tsa-url",
                    default=cfg.get("tsa_url"),
                    help="URL da TSA RFC 3161 para carimbo de tempo (ex: http://timestamp.iti.gov.br)")
    ap.add_argument("--portal-api-url",
                    default=cfg.get("portal_api_url"),
                    help="URL da API do portal BR-UTM para registro automático")

    args = ap.parse_args()

    # ── Validações ──────────────────────────────────────────────
    xml_path = Path(args.xml)
    if not xml_path.exists():
        print(f"\nERRO: Arquivo XML não encontrado: {xml_path}", file=sys.stderr)
        return 2

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cert_dir = Path(args.cert_dir)

    execution_uuid = str(uuid.uuid4())

    # ── Banner ──────────────────────────────────────────────────
    print(BANNER)
    print(f"  UUID:         {execution_uuid}")
    print(f"  Arquivo XML:  {xml_path.resolve()}")
    print(f"  USS:          {args.uss_nome}  [{args.uss_id}]")
    print(f"  Ambiente:     {args.ambiente}")
    print(f"  Escopo:       {args.escopo}")
    print(f"  Norma/Perfil: {args.norma_perfil}")
    print(f"  Saída:        {out_dir.resolve()}")
    if args.tsa_url:
        print(f"  TSA (ITI):    {args.tsa_url}")
    else:
        print(f"  TSA:          desativado (sem carimbo de tempo)")
    print()

    # ── Caminhos de saída ────────────────────────────────────────
    stem = xml_path.stem
    cert_docx   = out_dir / f"{stem}_certidao.docx"
    cert_pdf    = out_dir / f"{stem}_certidao.pdf"
    report_docx = out_dir / f"{stem}_relatorio_tecnico.docx"
    report_pdf  = out_dir / f"{stem}_relatorio_tecnico.pdf"
    out_json    = out_dir / f"{stem}_resultado.json"

    # ── Etapa 1: Geração de documentos ──────────────────────────
    print("[ 1/4 ] Gerando documentos DOCX e convertendo para PDF...")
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
        execution_uuid=execution_uuid,
    )
    print(f"  [OK] Certidão PDF:          {cert_pdf}")
    print(f"  [OK] Relatório Técnico PDF: {report_pdf}")

    # ── Etapa 2: Assinatura digital ─────────────────────────────
    cert_signed_pdf   = out_dir / f"{stem}_certidao_ASSINADA.pdf"
    report_signed_pdf = out_dir / f"{stem}_relatorio_tecnico_ASSINADO.pdf"

    if not args.sem_assinatura:
        tsa_label = args.tsa_url if args.tsa_url else "não configurada"
        print(f"\n[ 2/4 ] Assinando digitalmente os PDFs (PAdES)  —  TSA: {tsa_label}")
        cert_sha   = sign_pdf(cert_pdf, cert_signed_pdf, cert_dir,
                              reason="Certidão Oficial de Conformidade USS — BR-UTM",
                              tsa_url=args.tsa_url)
        report_sha = sign_pdf(report_pdf, report_signed_pdf, cert_dir,
                              reason="Relatório Técnico de Avaliação USS — BR-UTM",
                              tsa_url=args.tsa_url)

        result["cert_pdf_assinado"]       = str(cert_signed_pdf)
        result["report_pdf_assinado"]     = str(report_signed_pdf)
        result["cert_sha256_assinado"]    = cert_sha
        result["report_sha256_assinado"]  = report_sha

        # Atualiza JSON com hashes de assinatura
        out_json.write_text(
            json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    else:
        print("\n[ 2/4 ] Assinatura digital ignorada (--sem-assinatura).")

    # ── Etapa 3: Manifesto + Portal ──────────────────────────────
    manifesto_path = out_dir / f"manifesto_{execution_uuid}.json"
    print("\n[ 3/4 ] Gerando manifesto e registrando no portal...")
    manifesto = _build_manifesto(execution_uuid, result, args.uss_nome, args.uss_id)
    key_path = cert_dir / "signing_key.pem"
    if key_path.exists():
        manifesto = _sign_manifesto(manifesto, key_path)
        print(f"  [OK]  Manifesto assinado com RSA-PKCS1v15-SHA256")
    else:
        print(f"  [AVISO] Chave privada não encontrada — manifesto sem assinatura", file=sys.stderr)
    manifesto_path.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"  [OK]  Manifesto salvo: {manifesto_path.name}")

    if args.portal_api_url:
        print(f"  [...] Registrando no portal: {args.portal_api_url}")
        _register_portal(args.portal_api_url, manifesto)
    else:
        print(f"  [INFO] Portal não configurado (use --portal-api-url para registrar)")

    # Atualiza JSON com UUID e caminho do manifesto
    result["execution_uuid"] = execution_uuid
    result["manifesto_path"] = str(manifesto_path)
    out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")

    # ── Etapa 4: Resumo ──────────────────────────────────────────
    print("\n[ 4/4 ] ══════════ RESUMO FINAL ══════════")
    print(f"  UUID da execução:          {execution_uuid}")
    print(f"  Certidão nº:               {result['certidao_numero']}")
    print(f"  Código público:            {result['codigo_publico_autenticidade']}")
    print(f"  URL de verificação:        {result['verification_url']}")
    print(f"  Resultado final:           {result['resultado_final']}")
    print(f"  Hash XML-fonte:            {result['xml_sha256']}")
    print()
    print(f"  Certidão PDF:              {cert_pdf}")
    print(f"  Relatório Técnico PDF:     {report_pdf}")
    if not args.sem_assinatura:
        print(f"  Certidão ASSINADA:         {cert_signed_pdf}")
        print(f"  Relatório ASSINADO:        {report_signed_pdf}")
        print(f"  SHA-256 certidão assin.:   {result.get('cert_sha256_assinado', '-')}")
        print(f"  SHA-256 relatório assin.:  {result.get('report_sha256_assinado', '-')}")
    print(f"  Manifesto assinado:        {manifesto_path.name}")
    print(f"  JSON resultado:            {out_json}")
    print("═" * 46)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
