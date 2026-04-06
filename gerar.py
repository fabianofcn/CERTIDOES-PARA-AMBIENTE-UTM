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

import xml.etree.ElementTree as ET

import yaml
from cryptography.hazmat.primitives import hashes as crypto_hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding as asym_padding

# Adiciona diretório do projeto ao path
sys.path.insert(0, str(Path(__file__).parent))

from generate_br_utm_certidao_v4 import create_dual_issue  # noqa: E402
from sign_pdf import sign_pdf  # noqa: E402
from db_reporter import register_certidao, register_reprovacao  # noqa: E402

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


def validate_token(provided: str | None, expected: str | None) -> None:
    """Verifica token de autenticação. Aborta se inválido."""
    if not expected:          # token não configurado — acesso livre
        return
    if provided != expected:
        print(
            "\nERRO: Token de autenticação inválido.\n"
            "  Passe o valor correto com --token <TOKEN>\n"
            "  Configure o token em config.yaml (campo auth_token).",
            file=sys.stderr,
        )
        raise SystemExit(3)


def enrich_xml(
    xml_path: Path,
    out_path: Path,
    uss_nome: str,
    uss_id: str,
    ambiente: str,
    escopo: str,
    norma_perfil: str,
    execution_uuid: str,
) -> Path:
    """Gera output2.xml — cópia do XML original enriquecida com metadados da empresa."""
    tree = ET.parse(xml_path)
    root = tree.getroot()

    meta = ET.SubElement(root, "br-utm-metadata")
    ET.SubElement(meta, "uss_nome").text = uss_nome
    ET.SubElement(meta, "uss_id").text = uss_id
    ET.SubElement(meta, "ambiente").text = ambiente
    ET.SubElement(meta, "escopo").text = escopo
    ET.SubElement(meta, "norma_perfil").text = norma_perfil
    ET.SubElement(meta, "execution_uuid").text = execution_uuid
    ET.SubElement(meta, "emitido_em").text = (
        datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z"
    )

    ET.indent(tree, space="  ")
    tree.write(str(out_path), encoding="unicode", xml_declaration=True)
    return out_path


def _build_reprovacao_notificacao(
    execution_uuid: str,
    cert_number: str,
    public_code: str,
    uss_nome: str,
    uss_id: str,
    result: dict,
) -> dict:
    """Constrói o documento formal de notificação de reprovão."""
    failed_tests = result.get("failed_tests", [])
    summary = result.get("summary", {})
    return {
        "schema_version": "1.0",
        "tipo_documento": "NOTIFICACAO_REPROVACAO",
        "execution_uuid": execution_uuid,
        "emitido_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S") + "Z",
        "uss_id": uss_id,
        "uss_nome": uss_nome,
        "certidao_numero": cert_number,
        "codigo_publico_autenticidade": public_code,
        "resultado_final": "REPROVADO",
        "sumario": {
            "total_testes":      summary.get("total", 0),
            "testes_aprovados":  summary.get("pass", 0),
            "testes_reprovados": summary.get("fail", 0),
            "testes_pulados":    summary.get("skip", 0),
        },
        "nao_conformidades": [
            {
                "id": t.get("id"),
                "nome": t.get("name"),
                "mensagem": t.get("message") or "Teste falhou sem mensagem de erro",
            }
            for t in failed_tests
        ],
        "mensagem_formal": (
            f"O USS '{uss_nome}' (ID: {uss_id}) não atingiu os critérios mínimos de "
            f"conformidade exigidos. Foram identificadas "
            f"{result.get('summary', {}).get('fail', 0)} não-conformidade(s) nos testes automatizados. "
            "O provedor deve corrigir as falhas apontadas e submeter nova avaliação."
        ),
        "proximos_passos": [
            "Revisar as não-conformidades listadas neste documento.",
            "Corrigir os defeitos no software USS identificados.",
            "Executar nova bateria de testes com o Robot Framework.",
            "Submeter o novo output.xml para uma nova emissão de certidão.",
        ],
    }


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
    ap.add_argument("--token",
                    default=cfg.get("auth_token") or None,
                    help="Token de autenticação (deve coincidir com auth_token em config.yaml)")

    args = ap.parse_args()

    # ── Validações ───────────────────────────────────────────────────────────
    validate_token(args.token, cfg.get("auth_token") or None)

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

    # ── output2.xml enriquecido ──────────────────────────────────
    xml2_path = out_dir / f"{stem}_output2.xml"
    enrich_xml(
        xml_path, xml2_path,
        uss_nome=args.uss_nome, uss_id=args.uss_id,
        ambiente=args.ambiente, escopo=args.escopo,
        norma_perfil=args.norma_perfil, execution_uuid=execution_uuid,
    )
    print(f"  [OK] XML enriquecido (output2): {xml2_path.name}")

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

    # ── BD Relatórios (SQLite) ─────────────────────────────────────
    rowid = register_certidao(
        exec_uuid=execution_uuid,
        cert_number=result["certidao_numero"],
        public_code=result["codigo_publico_autenticidade"],
        uss_nome=args.uss_nome,
        uss_id=args.uss_id,
        resultado=result["resultado_final"],
        xml_sha256=result["xml_sha256"],
        cert_sha256=result.get("cert_sha256_assinado"),
        report_sha256=result.get("report_sha256_assinado"),
        manifesto_path=str(manifesto_path),
        xml2_path=str(xml2_path),
    )
    if rowid:
        print(f"  [OK]  Certidão registrada no BD SQLite (rowid={rowid})")
    else:
        print(f"  [INFO] Certidão já existia no BD (exec_uuid duplicado) — ignorado")

    # ── Fluxo formal Software Inválido (REPROVADO) ──────────────────
    if result["resultado_final"] == "REPROVADO":
        notif = _build_reprovacao_notificacao(
            execution_uuid=execution_uuid,
            cert_number=result["certidao_numero"],
            public_code=result["codigo_publico_autenticidade"],
            uss_nome=args.uss_nome,
            uss_id=args.uss_id,
            result=result,
        )
        notif_path = out_dir / f"notificacao_reprovacao_{execution_uuid}.json"
        notif_path.write_text(json.dumps(notif, ensure_ascii=False, indent=2), encoding="utf-8")
        register_reprovacao(
            exec_uuid=execution_uuid,
            cert_number=result["certidao_numero"],
            uss_nome=args.uss_nome,
            uss_id=args.uss_id,
            testes_falhos=result.get("summary", {}).get("fail", 0),
            notificacao_path=str(notif_path),
        )
        print(f"  [REPROVADO] Notificação formal gerada: {notif_path.name}")
        print(f"  [REPROVADO] Registrado no BD de reprovãoções")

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
