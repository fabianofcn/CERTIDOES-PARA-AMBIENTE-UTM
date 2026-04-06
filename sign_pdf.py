#!/usr/bin/env python3
"""
sign_pdf.py — Assinatura digital de PDF em padrão PAdES (auto-assinado para testes).

Para produção: substitua os arquivos certs/signing_key.pem e certs/signing_cert.pem
por um certificado emitido por AC credenciada ICP-Brasil.
"""
from __future__ import annotations

import hashlib
import sys
from datetime import datetime, timezone, timedelta
from io import BytesIO
from pathlib import Path
from typing import Optional

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from pyhanko.sign import signers
from pyhanko.sign import fields as sig_fields
from pyhanko.sign.signers.pdf_signer import PdfSignatureMetadata
from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
from pyhanko.sign.timestamps import HTTPTimeStamper

DEFAULT_CERT_DIR = Path(__file__).parent / "certs"


def generate_self_signed_cert(
    cert_dir: Path,
    cn: str = "BR-UTM Autoridade Certificadora de Testes",
    force: bool = False,
) -> tuple[Path, Path]:
    """Gera (ou reutiliza) chave RSA 2048 e certificado X.509 auto-assinado válido por 10 anos."""
    cert_dir.mkdir(parents=True, exist_ok=True)
    key_path = cert_dir / "signing_key.pem"
    cert_path = cert_dir / "signing_cert.pem"

    if key_path.exists() and cert_path.exists() and not force:
        return key_path, cert_path

    print("  [CERT] Gerando certificado auto-assinado para testes...", file=sys.stderr)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    key_path.write_bytes(
        key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        )
    )

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Brasil"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "BR-UTM Sistema Certificador"),
        x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, "Certificação USS"),
        x509.NameAttribute(NameOID.COMMON_NAME, cn),
    ])

    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(datetime.now(timezone.utc))
        .not_valid_after(datetime.now(timezone.utc) + timedelta(days=3650))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=None), critical=True
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=True,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(key.public_key()),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )

    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    print(f"  [CERT] Certificado gerado: {cert_path}", file=sys.stderr)
    return key_path, cert_path


def _try_build_timestamper(tsa_url: str) -> Optional[HTTPTimeStamper]:
    """Verifica conectividade básica com a TSA antes de usá-la."""
    try:
        import urllib.request
        urllib.request.urlopen(tsa_url, timeout=5)
    except Exception:
        # TSA inacessível — sinaliza para o chamador usar fallback
        return None
    return HTTPTimeStamper(tsa_url)


def sign_pdf(
    pdf_path: Path,
    signed_path: Path,
    cert_dir: Optional[Path] = None,
    reason: str = "Assinatura digital institucional BR-UTM",
    location: str = "Brasil",
    tsa_url: Optional[str] = None,
) -> str:
    """Assina digitalmente um PDF e retorna o SHA-256 do arquivo assinado.

    O campo de assinatura é inserido na primeira página (canto inferior esquerdo).
    Se tsa_url for fornecida mas inacessível, assina sem carimbo de tempo (fallback).
    Para produção, carregue key_path/cert_path de um HSM ou token ICP-Brasil.
    """
    if cert_dir is None:
        cert_dir = DEFAULT_CERT_DIR

    key_path, cert_path = generate_self_signed_cert(cert_dir)

    signer = signers.SimpleSigner.load(
        key_file=str(key_path),
        cert_file=str(cert_path),
    )

    timestamper: Optional[HTTPTimeStamper] = None
    if tsa_url:
        timestamper = _try_build_timestamper(tsa_url)
        if timestamper is None:
            print(
                f"  [AVISO] TSA '{tsa_url}' inacessível — assinando sem carimbo de tempo.",
                file=sys.stderr,
            )
        else:
            print(f"  [TSA]  Carimbo de tempo ITI ativado: {tsa_url}", file=sys.stderr)

    signed_path.parent.mkdir(parents=True, exist_ok=True)

    with open(pdf_path, "rb") as inf:
        w = IncrementalPdfFileWriter(inf)
        meta = PdfSignatureMetadata(
            field_name="AssinaturaBRUTM",
            reason=reason,
            location=location,
            certify=True,
        )
        out: BytesIO = signers.sign_pdf(
            w,
            signature_meta=meta,
            signer=signer,
            timestamper=timestamper,
            new_field_spec=sig_fields.SigFieldSpec(
                sig_field_name="AssinaturaBRUTM",
                on_page=0,
                box=(36, 36, 290, 72),
            ),
        )

    out.seek(0)
    signed_path.write_bytes(out.read())

    sha256 = hashlib.sha256(signed_path.read_bytes()).hexdigest()
    print(f"  [OK]  PDF assinado: {signed_path.name}", file=sys.stderr)
    print(f"  [SHA] {sha256}", file=sys.stderr)
    return sha256


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description="Assina digitalmente um PDF (PAdES)")
    ap.add_argument("--input", required=True, help="PDF de entrada")
    ap.add_argument("--output", required=True, help="PDF assinado de saída")
    ap.add_argument("--cert-dir", default=str(DEFAULT_CERT_DIR))
    ap.add_argument("--reason", default="Assinatura digital institucional BR-UTM")
    ap.add_argument("--tsa-url", default=None, help="URL da TSA RFC 3161 para carimbo de tempo")
    args = ap.parse_args()

    sha = sign_pdf(
        Path(args.input),
        Path(args.output),
        Path(args.cert_dir),
        args.reason,
        tsa_url=args.tsa_url,
    )
    print(sha)
