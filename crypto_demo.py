"""
crypto_demo.py - Step-by-step cryptographic demonstration.

Shows exactly how an XML file is protected by digital signature using
asymmetric RSA cryptography, from key generation to tamper verification.

Usage:
    python crypto_demo.py --xml inputs/output.xml
    python crypto_demo.py --xml inputs/output.xml --tamper   (simulates tampering)
    python crypto_demo.py --xml inputs/output.xml --step 3   (start from step 3)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import textwrap
import time
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa, padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey, RSAPublicKey
from cryptography.exceptions import InvalidSignature

# ---------------------------------------------------------------------------
# Terminal helpers
# ---------------------------------------------------------------------------

RESET  = "\033[0m"
BOLD   = "\033[1m"
DIM    = "\033[2m"
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
BLUE   = "\033[94m"
CYAN   = "\033[96m"
WHITE  = "\033[97m"

def _supports_color() -> bool:
    return hasattr(sys.stdout, "isatty") and sys.stdout.isatty()

def c(text: str, color: str) -> str:
    return f"{color}{text}{RESET}" if _supports_color() else text

def header(title: str, step: int, total: int = 6) -> None:
    bar = "═" * 64
    print(f"\n{c(bar, CYAN)}")
    print(c(f"  PASSO {step}/{total}  —  {title}", BOLD + CYAN))
    print(f"{c(bar, CYAN)}")

def section(label: str) -> None:
    print(f"\n  {c('▸', YELLOW)} {c(label, BOLD)}")

def ok(msg: str) -> None:
    print(f"  {c('✔', GREEN)} {msg}")

def info(msg: str) -> None:
    print(f"  {c('·', BLUE)} {msg}")

def warn(msg: str) -> None:
    print(f"  {c('⚠', YELLOW)} {c(msg, YELLOW)}")

def error(msg: str) -> None:
    print(f"  {c('✘', RED)} {c(msg, RED + BOLD)}")

def show_hex(label: str, data: bytes | str, max_bytes: int = 24) -> None:
    if isinstance(data, str):
        data = bytes.fromhex(data)
    hex_str = data.hex()
    visible = hex_str[: max_bytes * 2]
    suffix = f" ...({len(data)} bytes total)" if len(data) > max_bytes else ""
    print(f"  {c(label, DIM)}: {c(visible, WHITE)}{c(suffix, DIM)}")

def pause(msg: str = "Pressione ENTER para continuar...") -> None:
    print(f"\n  {c(msg, DIM)}", end="")
    input()

def separator() -> None:
    print(f"  {c('─' * 60, DIM)}")


# ---------------------------------------------------------------------------
# STEP 1 — Generate RSA key pair
# ---------------------------------------------------------------------------

def step1_generate_keys(keys_dir: Path) -> tuple[RSAPrivateKey, RSAPublicKey, Path, Path]:
    header("GERAÇÃO DO PAR DE CHAVES RSA", step=1)

    section("O que é criptografia assimétrica?")
    for line in textwrap.wrap(
        "Na criptografia assimétrica existem DOIS segredos matematicamente ligados: "
        "a Chave Privada (secreta, só você tem) e a Chave Pública (pública, qualquer "
        "um pode ter). O que a Chave Privada assina, somente a Chave Pública consegue "
        "verificar — e é impossível calcular a Privada a partir da Pública.", 62
    ):
        info(line)

    section("Parâmetros escolhidos")
    info("Algoritmo  : RSA (Rivest–Shamir–Adleman)")
    info("Tamanho    : 2048 bits  (número primo de 617 dígitos)")
    info("Expoente   : 65537  (número primo de Fermat F4 — padrão da indústria)")

    section("Gerando chaves...")
    t0 = time.perf_counter()
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    elapsed = time.perf_counter() - t0
    public_key = private_key.public_key()

    ok(f"Par de chaves gerado em {elapsed:.3f}s")

    # Show key numbers
    priv_numbers = private_key.private_numbers()
    pub_numbers  = public_key.public_numbers()
    section("Estrutura interna da chave RSA")
    info(f"n (módulo público) = {str(pub_numbers.n)[:60]}...")
    info(f"e (expoente públic) = {pub_numbers.e}")
    info(f"p (fator primo 1)   = {str(priv_numbers.p)[:40]}...  [SECRETO]")
    info(f"q (fator primo 2)   = {str(priv_numbers.q)[:40]}...  [SECRETO]")
    info(f"d (expoente privado)= {str(priv_numbers.d)[:40]}...  [SECRETO]")

    # Save to disk
    keys_dir.mkdir(parents=True, exist_ok=True)
    priv_path = keys_dir / "demo_private_key.pem"
    pub_path  = keys_dir / "demo_public_key.pem"

    priv_path.write_bytes(
        private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.TraditionalOpenSSL,
            serialization.NoEncryption(),
        )
    )
    pub_path.write_bytes(
        public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    section("Arquivos gravados em disco")
    ok(f"Chave PRIVADA : {priv_path}")
    ok(f"Chave PÚBLICA : {pub_path}")

    separator()
    info("A chave PRIVADA nunca sai do servidor que emitiu o documento.")
    info("A chave PÚBLICA pode (e deve) ser distribuída livremente.")

    return private_key, public_key, priv_path, pub_path


# ---------------------------------------------------------------------------
# STEP 2 — Read and hash the XML
# ---------------------------------------------------------------------------

def step2_hash_xml(xml_path: Path) -> str:
    header("LEITURA E HASH DO ARQUIVO XML", step=2)

    section("Por que calcular um hash?")
    for line in textwrap.wrap(
        "Um hash SHA-256 é uma 'impressão digital' do arquivo. Qualquer alteração "
        "mínima — mesmo um único espaço a mais — produz um hash completamente diferente. "
        "É matematicamente impossível criar dois arquivos distintos com o mesmo hash "
        "(colisão resistente).", 62
    ):
        info(line)

    section("Lendo o arquivo")
    xml_bytes = xml_path.read_bytes()
    ok(f"Arquivo      : {xml_path.name}")
    ok(f"Tamanho      : {len(xml_bytes):,} bytes")
    ok(f"Primeiros 80 bytes (raw):")
    print(f"  {c(xml_bytes[:80].decode('utf-8', errors='replace').strip(), DIM)}")

    section("Calculando SHA-256")
    t0 = time.perf_counter()
    digest = hashlib.sha256(xml_bytes).hexdigest()
    elapsed = time.perf_counter() - t0

    ok(f"Hash SHA-256 calculado em {elapsed*1000:.3f}ms:")
    print(f"\n    {c(digest, GREEN + BOLD)}\n")

    separator()
    info("Este hash de 64 caracteres hexadecimais representa 256 bits.")
    info("Alterar 1 bit no XML → hash completamente diferente (efeito avalanche).")

    return digest


# ---------------------------------------------------------------------------
# STEP 3 — Sign the hash with the private key
# ---------------------------------------------------------------------------

def step3_sign(private_key: RSAPrivateKey, xml_hash: str) -> bytes:
    header("ASSINATURA DIGITAL COM A CHAVE PRIVADA", step=3)

    section("O que acontece matematicamente")
    for line in textwrap.wrap(
        "A assinatura NÃO cifra o arquivo inteiro — ela assina apenas o hash (32 bytes). "
        "O algoritmo aplica a operação matemática: Assinatura = hash^d mod n, onde d é o "
        "expoente privado e n é o módulo RSA. O resultado é uma sequência de 256 bytes "
        "que só pode ser produzida por quem tem a chave privada.", 62
    ):
        info(line)

    section("Parâmetros de assinatura")
    info("Esquema  : PKCS#1 v1.5 (RSA-PKCS1v15)")
    info("Hash     : SHA-256")
    info("Entrada  : hash do XML (32 bytes = 256 bits)")

    section("Assinando...")
    hash_bytes = bytes.fromhex(xml_hash)

    t0 = time.perf_counter()
    signature = private_key.sign(
        hash_bytes,
        padding.PKCS1v15(),
        hashes.SHA256(),
    )
    elapsed = time.perf_counter() - t0

    ok(f"Assinatura gerada em {elapsed*1000:.3f}ms")
    ok(f"Tamanho da assinatura: {len(signature)} bytes (2048 bits — tamanho do módulo RSA)")
    show_hex("Assinatura (hex)", signature, max_bytes=32)

    separator()
    info("Esta assinatura é ÚNICA para este hash + esta chave privada.")
    info("Sem a chave privada é computacionalmente impossível forjar.")

    return signature


# ---------------------------------------------------------------------------
# STEP 4 — Save the signed bundle (JSON manifest)
# ---------------------------------------------------------------------------

def step4_save_manifest(
    xml_path: Path,
    xml_hash: str,
    signature: bytes,
    pub_path: Path,
    output_dir: Path,
) -> Path:
    header("GERAÇÃO DO MANIFESTO DE RASTREABILIDADE", step=4)

    section("O que é o manifesto?")
    for line in textwrap.wrap(
        "O manifesto é um arquivo JSON que reúne: a identidade do arquivo original, "
        "o hash calculado e a assinatura digital. Ele é o 'envelope lacrado' que "
        "qualquer pessoa pode usar para verificar a autenticidade do XML — sem precisar "
        "da chave privada, apenas da pública.", 62
    ):
        info(line)

    manifest = {
        "schema": "br-utm-crypto-demo/v1",
        "emitido_em": datetime.now(timezone.utc).isoformat(),
        "arquivo_xml": xml_path.name,
        "xml_tamanho_bytes": xml_path.stat().st_size,
        "hash_algoritmo": "SHA-256",
        "hash_xml": xml_hash,
        "assinatura": {
            "algoritmo": "RSA-PKCS1v15-SHA256",
            "chave_publica_arquivo": pub_path.name,
            "assinatura_hex": signature.hex(),
            "assinatura_tamanho_bytes": len(signature),
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "demo_manifesto.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    ok(f"Manifesto salvo: {manifest_path}")

    section("Conteúdo do manifesto")
    for k, v in manifest.items():
        if k == "assinatura":
            info(f"assinatura.algoritmo       : {v['algoritmo']}")
            info(f"assinatura.chave_publica   : {v['chave_publica_arquivo']}")
            info(f"assinatura.hex (primeiros) : {v['assinatura_hex'][:48]}...")
        else:
            info(f"{k:<30}: {v}")

    separator()
    info("O manifesto + a chave pública = tudo que o verificador precisa.")
    info("Não é necessário ter o XML original para verificar a assinatura.")

    return manifest_path


# ---------------------------------------------------------------------------
# STEP 5 — Optionally tamper with the XML for demo purposes
# ---------------------------------------------------------------------------

def step5_tamper(xml_path: Path, tampered_path: Path) -> Path:
    header("SIMULAÇÃO DE ADULTERAÇÃO DO ARQUIVO", step=5)

    section("O que vamos fazer")
    warn("ATENÇÃO: Simulação de adulteração.")
    for line in textwrap.wrap(
        "Vamos criar uma cópia do XML com uma pequena alteração — como se um "
        "adversário tivesse modificado o resultado de um teste de FAIL para PASS. "
        "Isso demonstra que qualquer manipulação é detectável.", 62
    ):
        info(line)

    original = xml_path.read_bytes()
    tampered = original.replace(b"FAIL", b"PASS", 1)

    if tampered == original:
        tampered = original.replace(b"fail", b"PASS", 1)
    if tampered == original:
        # Generic fallback: insert a space in the middle
        mid = len(original) // 2
        tampered = original[:mid] + b" " + original[mid:]

    tampered_path.write_bytes(tampered)

    original_hash = hashlib.sha256(original).hexdigest()
    tampered_hash = hashlib.sha256(tampered).hexdigest()

    section("Comparação dos hashes")
    ok(f"Hash do original  : {original_hash}")
    warn(f"Hash do adulterado: {tampered_hash}")

    section("Diferença visual dos hashes")
    matches = sum(a == b for a, b in zip(original_hash, tampered_hash))
    pct = matches / len(original_hash) * 100
    info(f"Caracteres iguais : {matches}/{len(original_hash)} ({pct:.0f}%)")
    warn("Mesmo 1 byte alterado produz hashes totalmente diferentes (efeito avalanche).")

    ok(f"Arquivo adulterado salvo: {tampered_path.name}")

    return tampered_path


# ---------------------------------------------------------------------------
# STEP 6 — Verify: load public key, recompute hash, compare signature
# ---------------------------------------------------------------------------

def step6_verify(
    xml_to_verify: Path,
    manifest_path: Path,
    pub_path: Path,
    is_tampered: bool = False,
) -> bool:
    header("VERIFICAÇÃO DA AUTENTICIDADE", step=6)

    section("Processo de verificação — o que acontece")
    steps_txt = [
        "1. Carregar a chave PÚBLICA (não precisamos da privada)",
        "2. Ler o manifesto e extrair: hash registrado + assinatura",
        "3. Calcular o hash SHA-256 do arquivo a verificar",
        "4. Aplicar a operação inversa: hash_recuperado = assinatura^e mod n",
        "5. Comparar hash_recuperado com hash_calculado no passo 3",
        "6. Se iguais → arquivo autêntico. Se diferentes → adulterado.",
    ]
    for s in steps_txt:
        info(s)

    # Load public key
    section("Carregando chave pública")
    raw_pub = pub_path.read_bytes()
    public_key: RSAPublicKey = serialization.load_pem_public_key(raw_pub)  # type: ignore
    pub_numbers = public_key.public_numbers()
    ok(f"Chave pública carregada de: {pub_path.name}")
    info(f"n (módulo) = {str(pub_numbers.n)[:60]}...")
    info(f"e (expoente) = {pub_numbers.e}")

    # Load manifest
    section("Lendo manifesto")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    recorded_hash = manifest["hash_xml"]
    signature_hex = manifest["assinatura"]["assinatura_hex"]
    signature     = bytes.fromhex(signature_hex)

    ok(f"Hash registrado no manifesto : {recorded_hash}")
    show_hex("Assinatura no manifesto", signature, max_bytes=16)

    # Recompute hash of the file being verified
    section(f"Calculando hash do arquivo: {xml_to_verify.name}")
    xml_bytes    = xml_to_verify.read_bytes()
    current_hash = hashlib.sha256(xml_bytes).hexdigest()

    if current_hash == recorded_hash:
        ok(f"Hash calculado   : {current_hash}")
        ok("Hash bate com o manifesto ✔")
    else:
        error(f"Hash calculado   : {current_hash}")
        error(f"Hash no manifesto: {recorded_hash}")
        error("Os hashes NÃO coincidem — arquivo foi modificado!")

    # Verify signature cryptographically
    section("Verificando assinatura RSA")
    info("Operação: verificar se signature^e mod n == SHA256(hash_registrado)")

    hash_bytes = bytes.fromhex(recorded_hash)
    verified = False
    try:
        public_key.verify(
            signature,
            hash_bytes,
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        verified = True
    except InvalidSignature:
        verified = False

    separator()

    # Final verdict
    hash_matches = current_hash == recorded_hash
    authentic    = verified and hash_matches

    if authentic and not is_tampered:
        print(f"\n  {'═'*60}")
        print(f"  {c('✔  DOCUMENTO AUTÊNTICO E ÍNTEGRO', GREEN + BOLD)}")
        print(f"  {'═'*60}")
        ok("A assinatura RSA é matematicamente válida.")
        ok("O hash do arquivo bate com o manifesto assinado.")
        ok("O arquivo não foi modificado desde a assinatura.")
    elif is_tampered:
        print(f"\n  {'═'*60}")
        print(f"  {c('✘  ADULTERAÇÃO DETECTADA!', RED + BOLD)}")
        print(f"  {'═'*60}")
        error("O hash do arquivo DIFERE do hash no manifesto.")
        error("O arquivo foi modificado após a assinatura.")
        if not verified:
            error("A verificação criptográfica da assinatura FALHOU.")
        else:
            warn("A assinatura RSA do hash original ainda é válida,")
            warn("mas o hash do arquivo atual não confere → adulterado.")
    else:
        print(f"\n  {'═'*60}")
        print(f"  {c('✘  VERIFICAÇÃO FALHOU', RED + BOLD)}")
        print(f"  {'═'*60}")
        error("Não foi possível confirmar a autenticidade do documento.")

    return authentic


# ---------------------------------------------------------------------------
# STEP 6b — Show key recovery explanation
# ---------------------------------------------------------------------------

def step_explain_key_recovery(pub_path: Path) -> None:
    header("COMO A CHAVE PÚBLICA RECUPERA A ASSINATURA", step=6)

    section("A matemática por trás (simplificada)")
    lines = [
        "ASSINAR  (chave privada): s = hash^d  mod n",
        "VERIFICAR (chave pública): h = s^e     mod n",
        "",
        "Se h == SHA256(arquivo), a assinatura é válida.",
        "",
        "Por que funciona?",
        "  (hash^d)^e mod n == hash^(d*e) mod n == hash mod n",
        "  Isso decorre do Teorema de Euler / Teorema de Fermat.",
        "",
        "Por que é seguro?",
        "  Calcular d a partir de e e n exige fatorar n em p*q.",
        "  Para n de 2048 bits, isso levaria ~10^28 anos com",
        "  computadores clássicos atuais.",
    ]
    for line in lines:
        if line == "":
            print()
        elif line.startswith("  "):
            info(line.strip())
        else:
            ok(line)

    section("Na prática (o que o código faz)")
    info("public_key.verify(signature, hash_bytes, PKCS1v15(), SHA256())")
    info("  → OpenSSL calcula internamente: s^e mod n")
    info("  → Compara com o hash esperado")
    info("  → Lança InvalidSignature se diferente")

    section("Distribuição de chaves")
    raw_pub = pub_path.read_bytes()
    public_key: RSAPublicKey = serialization.load_pem_public_key(raw_pub)  # type: ignore
    pub_numbers = public_key.public_numbers()
    info(f"n (módulo) = {str(pub_numbers.n)[:60]}...")
    info(f"e (expoente) = {pub_numbers.e}")
    raw_pem = pub_path.read_text()
    lines_pem = raw_pem.strip().splitlines()
    section("Arquivo PEM da chave pública")
    info(lines_pem[0])
    info(lines_pem[1][:40] + "...")
    info("...")
    info(lines_pem[-1])
    ok(f"Arquivo completo: {pub_path}")


# ---------------------------------------------------------------------------
# Summary report
# ---------------------------------------------------------------------------

def print_summary(
    xml_path: Path,
    priv_path: Path,
    pub_path: Path,
    manifest_path: Path,
    xml_hash: str,
    authentic: bool,
    tampered: bool,
) -> None:
    bar = "═" * 64
    print(f"\n{c(bar, CYAN)}")
    print(c("  RESUMO DA DEMONSTRAÇÃO", BOLD + CYAN))
    print(f"{c(bar, CYAN)}\n")

    rows = [
        ("XML de entrada",          xml_path.name),
        ("Hash SHA-256 do XML",     xml_hash[:32] + "..."),
        ("Chave privada gerada",    str(priv_path)),
        ("Chave pública gerada",    str(pub_path)),
        ("Manifesto assinado",      str(manifest_path)),
        ("Adulteração simulada",    "SIM" if tampered else "NÃO"),
        ("Resultado verificação",   c("AUTÊNTICO ✔", GREEN) if authentic else c("ADULTERADO ✘", RED)),
    ]

    for label, value in rows:
        label_fmt = c(f"  {label:<30}", DIM)
        print(f"{label_fmt}: {value}")

    print(f"\n{c(bar, CYAN)}\n")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(
        description="Demonstração educacional de assinatura digital RSA para o BR-UTM",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=textwrap.dedent("""\
            Exemplos:
              python crypto_demo.py --xml inputs/output.xml
              python crypto_demo.py --xml inputs/output.xml --tamper
              python crypto_demo.py --xml inputs/output.xml --from-step 3
        """),
    )
    ap.add_argument("--xml",        required=True, help="Caminho para o arquivo XML de entrada")
    ap.add_argument("--tamper",     action="store_true", help="Simula adulteração do arquivo após assinatura")
    ap.add_argument("--from-step",  type=int, default=1, metavar="N", help="Inicia a partir do passo N (1–6)")
    ap.add_argument("--no-pause",   action="store_true", help="Não espera ENTER entre os passos")
    ap.add_argument("--keys-dir",   default="certs/demo", help="Pasta para salvar as chaves geradas")
    ap.add_argument("--output-dir", default="outputs/demo", help="Pasta para salvar o manifesto")
    args = ap.parse_args()

    xml_path   = Path(args.xml)
    keys_dir   = Path(args.keys_dir)
    output_dir = Path(args.output_dir)
    from_step  = args.from_step
    do_pause   = not args.no_pause and sys.stdout.isatty()

    if not xml_path.exists():
        print(f"[ERRO] Arquivo XML não encontrado: {xml_path}", file=sys.stderr)
        return 1

    # Banner
    bar = "═" * 64
    print(f"\n{c(bar, CYAN)}")
    print(c("  BR-UTM — Demonstração de Criptografia Assimétrica RSA", BOLD + WHITE))
    print(c("  Cada passo mostra o que acontece internamente", DIM))
    print(f"{c(bar, CYAN)}")
    if args.tamper:
        warn("Modo ADULTERAÇÃO ativo — o arquivo será modificado antes da verificação.")
    if from_step > 1:
        warn(f"Iniciando a partir do passo {from_step}.")

    # Paths used across steps
    priv_path    = keys_dir / "demo_private_key.pem"
    pub_path     = keys_dir / "demo_public_key.pem"
    manifest_path = output_dir / "demo_manifesto.json"
    tampered_path = output_dir / "output_adulterado.xml"

    private_key: RSAPrivateKey | None = None
    public_key:  RSAPublicKey  | None = None
    xml_hash:    str           = ""
    signature:   bytes         = b""

    # ── STEP 1 ─────────────────────────────────────────────────────────────
    if from_step <= 1:
        private_key, public_key, priv_path, pub_path = step1_generate_keys(keys_dir)
        if do_pause:
            pause()
    else:
        # Load existing keys
        if priv_path.exists() and pub_path.exists():
            from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key
            private_key = load_pem_private_key(priv_path.read_bytes(), password=None)  # type: ignore
            public_key  = load_pem_public_key(pub_path.read_bytes())                   # type: ignore
            info(f"Chaves carregadas de {keys_dir}")
        else:
            error(f"Chaves não encontradas em {keys_dir}. Execute sem --from-step primeiro.")
            return 1

    # ── STEP 2 ─────────────────────────────────────────────────────────────
    if from_step <= 2:
        xml_hash = step2_hash_xml(xml_path)
        if do_pause:
            pause()

    # ── STEP 3 ─────────────────────────────────────────────────────────────
    if from_step <= 3:
        if not xml_hash:
            xml_hash = hashlib.sha256(xml_path.read_bytes()).hexdigest()
        assert private_key is not None
        signature = step3_sign(private_key, xml_hash)
        if do_pause:
            pause()

    # ── STEP 4 ─────────────────────────────────────────────────────────────
    if from_step <= 4:
        if not xml_hash:
            xml_hash = hashlib.sha256(xml_path.read_bytes()).hexdigest()
        if not signature:
            assert private_key is not None
            signature = private_key.sign(bytes.fromhex(xml_hash), padding.PKCS1v15(), hashes.SHA256())
        manifest_path = step4_save_manifest(xml_path, xml_hash, signature, pub_path, output_dir)
        if do_pause:
            pause()
    else:
        if not manifest_path.exists():
            error(f"Manifesto não encontrado: {manifest_path}. Execute sem --from-step primeiro.")
            return 1

    # ── STEP 5 (optional tamper) ────────────────────────────────────────────
    xml_to_verify = xml_path
    is_tampered   = False

    if args.tamper:
        if from_step <= 5:
            tampered_path = step5_tamper(xml_path, tampered_path)
            xml_to_verify = tampered_path
            is_tampered   = True
            if do_pause:
                pause()
        else:
            if tampered_path.exists():
                xml_to_verify = tampered_path
                is_tampered   = True
            else:
                warn("Arquivo adulterado não encontrado; usando original.")

    # ── STEP 6 ─────────────────────────────────────────────────────────────
    step_explain_key_recovery(pub_path)
    if do_pause:
        pause()

    authentic = step6_verify(xml_to_verify, manifest_path, pub_path, is_tampered)

    # ── SUMMARY ────────────────────────────────────────────────────────────
    if not xml_hash:
        xml_hash = hashlib.sha256(xml_path.read_bytes()).hexdigest()

    print_summary(xml_path, priv_path, pub_path, manifest_path, xml_hash, authentic, is_tampered)

    return 0 if (authentic or is_tampered) else 1


if __name__ == "__main__":
    sys.exit(main())

