#!/usr/bin/env python3
"""
tests/test_br_utm_certidao.py — Testes automatizados BR-UTM Certidão v4

Cobre:
  - parse_robot_xml: leitura e extração do XML do Robot Framework
  - Funções utilitárias: make_cert_number, make_public_code, decision_from_summary
  - UUID por execução: unicidade e formato
  - Manifesto JSON: campos obrigatórios e assinatura RSA
  - Fluxo completo (integração): gerar.py end-to-end com XML real
  - sign_pdf: assinatura PAdES e hash SHA-256
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# Root do projeto
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from generate_br_utm_certidao_v4 import (
    build_verification_url,
    decision_from_summary,
    make_cert_number,
    make_public_code,
    parse_robot_xml,
    sha256_file,
)

XML_REAL = PROJECT_ROOT / "inputs" / "output.xml"
CERT_DIR = PROJECT_ROOT / "certs"

# ─────────────────────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────────────────────

@pytest.fixture()
def xml_pass(tmp_path) -> Path:
    """XML mínimo válido com todos os testes passando."""
    content = """\
<?xml version="1.0" encoding="UTF-8"?>
<robot generator="Robot 7.0 (Python 3.12)" generated="2026-03-23T10:00:00" schemaversion="5">
  <suite id="s1" name="USS Tests">
    <suite id="s1-s1" name="Flight Plan">
      <test id="s1-s1-t1" name="Test Approve">
        <doc>Teste de aprovacao</doc>
        <status status="PASS" start="2026-03-23T10:00:01" elapsed="1.0"/>
      </test>
    </suite>
  </suite>
  <statistics>
    <total>
      <stat pass="1" fail="0" skip="0">All Tests</stat>
    </total>
  </statistics>
</robot>"""
    p = tmp_path / "pass.xml"
    p.write_text(content, encoding="utf-8")
    return p


@pytest.fixture()
def xml_fail(tmp_path) -> Path:
    """XML mínimo válido com um teste falhando."""
    content = """\
<?xml version="1.0" encoding="UTF-8"?>
<robot generator="Robot 7.0 (Python 3.12)" generated="2026-03-23T10:00:00" schemaversion="5">
  <suite id="s1" name="USS Tests">
    <suite id="s1-s1" name="Flight Plan">
      <test id="s1-s1-t1" name="Test Fail">
        <doc>Teste reprovado</doc>
        <status status="FAIL" start="2026-03-23T10:00:01" elapsed="2.0">Motivo da falha</status>
      </test>
    </suite>
  </suite>
  <statistics>
    <total>
      <stat pass="0" fail="1" skip="0">All Tests</stat>
    </total>
  </statistics>
</robot>"""
    p = tmp_path / "fail.xml"
    p.write_text(content, encoding="utf-8")
    return p


@pytest.fixture()
def xml_empty_stats(tmp_path) -> Path:
    """XML sem seção de statistics — testa fallback defensivo."""
    content = """\
<?xml version="1.0" encoding="UTF-8"?>
<robot generator="Robot 7.0" generated="2026-03-23T10:00:00" schemaversion="5">
  <suite id="s1" name="Vazio"/>
</robot>"""
    p = tmp_path / "empty.xml"
    p.write_text(content, encoding="utf-8")
    return p


# ─────────────────────────────────────────────────────────────────────────────
# 1. parse_robot_xml
# ─────────────────────────────────────────────────────────────────────────────

class TestParseRobotXml:

    def test_parse_xml_pass_summary(self, xml_pass):
        result = parse_robot_xml(xml_pass)
        assert result["summary"]["pass"] == 1
        assert result["summary"]["fail"] == 0
        assert result["summary"]["skip"] == 0
        assert result["summary"]["total"] == 1
        assert result["summary"]["status"] == "PASS"

    def test_parse_xml_fail_summary(self, xml_fail):
        result = parse_robot_xml(xml_fail)
        assert result["summary"]["pass"] == 0
        assert result["summary"]["fail"] == 1
        assert result["summary"]["status"] == "FAIL"

    def test_parse_xml_tests_list(self, xml_pass):
        result = parse_robot_xml(xml_pass)
        assert len(result["tests"]) == 1
        t = result["tests"][0]
        assert t["name"] == "Test Approve"
        assert t["status"] == "PASS"
        assert t["elapsed"] == "1.0"

    def test_parse_xml_fail_test_message(self, xml_fail):
        result = parse_robot_xml(xml_fail)
        ft = result["failed_tests"]
        assert len(ft) == 1
        assert ft[0]["message"] == "Motivo da falha"

    def test_parse_xml_metadata(self, xml_pass):
        result = parse_robot_xml(xml_pass)
        assert "Robot 7.0" in result["generator"]
        assert result["schema_version"] == "5"
        assert result["generated"] == "2026-03-23T10:00:00"

    def test_parse_xml_has_sha256(self, xml_pass):
        result = parse_robot_xml(xml_pass)
        assert len(result["xml_sha256"]) == 64  # SHA-256 hex

    def test_parse_xml_empty_stats_fallback(self, xml_empty_stats):
        """Sem <statistics>, deve retornar zeros sem lançar exceção."""
        result = parse_robot_xml(xml_empty_stats)
        assert result["summary"]["pass"] == 0
        assert result["summary"]["fail"] == 0
        assert result["summary"]["total"] == 0

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_parse_xml_real(self):
        result = parse_robot_xml(XML_REAL)
        assert isinstance(result["summary"]["total"], int)
        assert result["summary"]["total"] > 0


# ─────────────────────────────────────────────────────────────────────────────
# 2. Utilitários
# ─────────────────────────────────────────────────────────────────────────────

class TestUtilities:

    def test_make_cert_number_format(self):
        n = make_cert_number()
        assert n.startswith("BR-UTM-CERT-")
        parts = n.split("-")
        assert len(parts) == 5

    def test_make_cert_number_unique(self):
        import time
        n1 = make_cert_number()
        time.sleep(1.1)
        n2 = make_cert_number()
        assert n1 != n2

    def test_make_public_code_format(self):
        code = make_public_code("BR-UTM-CERT-20260323-120000", "USS-001", "abc123")
        assert code.startswith("BRU-")
        parts = code.split("-")
        assert len(parts) == 4
        assert all(len(p) == 6 for p in parts[1:])

    def test_make_public_code_deterministic(self):
        c1 = make_public_code("CERT-1", "USS-001", "sha256abc")
        c2 = make_public_code("CERT-1", "USS-001", "sha256abc")
        assert c1 == c2

    def test_make_public_code_changes_with_input(self):
        c1 = make_public_code("CERT-1", "USS-001", "sha256abc")
        c2 = make_public_code("CERT-2", "USS-001", "sha256abc")
        assert c1 != c2

    def test_decision_approved(self):
        assert decision_from_summary({"fail": 0}) == "APROVADO"

    def test_decision_rejected(self):
        assert decision_from_summary({"fail": 1}) == "REPROVADO"
        assert decision_from_summary({"fail": 5}) == "REPROVADO"

    def test_build_verification_url(self):
        url = build_verification_url("https://br-utm.gov.br/certidoes", "CERT-1", "BRU-AA-BB-CC")
        assert "CERT-1" in url
        assert "BRU-AA-BB-CC" in url
        assert url.startswith("https://")

    def test_sha256_file(self, tmp_path):
        f = tmp_path / "test.txt"
        f.write_bytes(b"hello world")
        expected = hashlib.sha256(b"hello world").hexdigest()
        assert sha256_file(f) == expected


# ─────────────────────────────────────────────────────────────────────────────
# 3. UUID por execução
# ─────────────────────────────────────────────────────────────────────────────

class TestExecutionUUID:

    def test_uuid_is_valid_v4(self):
        u = str(uuid.uuid4())
        parsed = uuid.UUID(u, version=4)
        assert parsed.version == 4

    def test_uuid_unique_per_call(self):
        uuids = {str(uuid.uuid4()) for _ in range(100)}
        assert len(uuids) == 100

    def test_uuid_format(self):
        u = str(uuid.uuid4())
        parts = u.split("-")
        assert len(parts) == 5
        assert len(parts[0]) == 8
        assert len(parts[4]) == 12


# ─────────────────────────────────────────────────────────────────────────────
# 4. Manifesto JSON
# ─────────────────────────────────────────────────────────────────────────────

class TestManifesto:

    def _make_result(self, uuid_str: str) -> dict:
        return {
            "execution_uuid": uuid_str,
            "certidao_numero": "BR-UTM-CERT-20260323-120000",
            "codigo_publico_autenticidade": "BRU-AA1111-BB2222-CC3333",
            "resultado_final": "APROVADO",
            "verification_url": "https://br-utm.gov.br/certidoes/verificar?certidao=X&codigo=Y",
            "xml_sha256": "a" * 64,
            "cert_sha256_assinado": "b" * 64,
            "report_sha256_assinado": "c" * 64,
        }

    def test_manifesto_campos_obrigatorios(self):
        from gerar import _build_manifesto
        execution_uuid = str(uuid.uuid4())
        result = self._make_result(execution_uuid)
        manifesto = _build_manifesto(execution_uuid, result, "USS Teste", "USS-TEST-001")

        assert manifesto["execution_uuid"] == execution_uuid
        assert manifesto["uss_id"] == "USS-TEST-001"
        assert manifesto["uss_nome"] == "USS Teste"
        assert manifesto["resultado_final"] == "APROVADO"
        assert "hashes" in manifesto
        assert manifesto["hashes"]["xml_fonte"] == "a" * 64
        assert manifesto["hashes"]["certidao_pdf_assinada"] == "b" * 64
        assert manifesto["hashes"]["relatorio_pdf_assinado"] == "c" * 64
        assert manifesto["schema_version"] == "1.0"
        assert manifesto["emitido_em"].endswith("Z")

    def test_manifesto_assinatura_rsa(self):
        from gerar import _build_manifesto, _sign_manifesto
        execution_uuid = str(uuid.uuid4())
        result = self._make_result(execution_uuid)
        manifesto = _build_manifesto(execution_uuid, result, "USS Teste", "USS-TEST-001")

        key_path = CERT_DIR / "signing_key.pem"
        if not key_path.exists():
            pytest.skip("Chave privada não encontrada em certs/")

        manifesto_assinado = _sign_manifesto(manifesto, key_path)
        assert "assinatura_manifesto" in manifesto_assinado
        assert manifesto_assinado["assinatura_manifesto"]["algoritmo"] == "RSA-PKCS1v15-SHA256"
        hex_sig = manifesto_assinado["assinatura_manifesto"]["assinatura_hex"]
        assert len(hex_sig) > 0
        # Verifica que é hex válido
        int(hex_sig, 16)

    def test_manifesto_assinatura_verificavel(self):
        """Verifica que a assinatura RSA do manifesto pode ser validada com a chave pública."""
        from gerar import _build_manifesto, _sign_manifesto
        from cryptography.hazmat.primitives import hashes as crypto_hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding as asym_padding
        from cryptography import x509

        key_path = CERT_DIR / "signing_key.pem"
        cert_path = CERT_DIR / "signing_cert.pem"
        if not key_path.exists() or not cert_path.exists():
            pytest.skip("Certificados não encontrados em certs/")

        execution_uuid = str(uuid.uuid4())
        result = self._make_result(execution_uuid)
        manifesto = _build_manifesto(execution_uuid, result, "USS Teste", "USS-TEST-001")
        manifesto_assinado = _sign_manifesto(manifesto, key_path)

        # Reconstrói o payload da mesma forma que _sign_manifesto
        payload = json.dumps(
            {k: v for k, v in manifesto_assinado.items() if k != "assinatura_manifesto"},
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")

        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        public_key = cert.public_key()
        sig = bytes.fromhex(manifesto_assinado["assinatura_manifesto"]["assinatura_hex"])

        # Deve verificar sem lançar exceção
        public_key.verify(sig, payload, asym_padding.PKCS1v15(), crypto_hashes.SHA256())


# ─────────────────────────────────────────────────────────────────────────────
# 5. Assinatura digital (sign_pdf)
# ─────────────────────────────────────────────────────────────────────────────

class TestSignPdf:

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_sign_pdf_gera_arquivo(self, tmp_path):
        from sign_pdf import sign_pdf as do_sign
        # Usa um PDF de saída existente se disponível
        pdf_in = PROJECT_ROOT / "outputs" / "output_certidao.pdf"
        if not pdf_in.exists():
            pytest.skip("PDF de entrada não encontrado em outputs/")

        pdf_out = tmp_path / "signed_test.pdf"
        sha = do_sign(pdf_in, pdf_out, CERT_DIR)

        assert pdf_out.exists()
        assert len(sha) == 64   # SHA-256 hex
        assert sha == hashlib.sha256(pdf_out.read_bytes()).hexdigest()

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_sign_pdf_hash_difere_original(self, tmp_path):
        from sign_pdf import sign_pdf as do_sign
        pdf_in = PROJECT_ROOT / "outputs" / "output_certidao.pdf"
        if not pdf_in.exists():
            pytest.skip("PDF de entrada não encontrado em outputs/")

        pdf_out = tmp_path / "signed_test.pdf"
        do_sign(pdf_in, pdf_out, CERT_DIR)

        # PDF assinado deve ser diferente do original
        assert pdf_in.read_bytes() != pdf_out.read_bytes()


# ─────────────────────────────────────────────────────────────────────────────
# 6. Fluxo completo — integração (gerar.py end-to-end)
# ─────────────────────────────────────────────────────────────────────────────

class TestFluxoCompleto:

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_gerar_py_executa_sem_erro(self, tmp_path):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(XML_REAL),
             "--out-dir", str(tmp_path),
             "--cert-dir", str(CERT_DIR)],
            capture_output=True, text=True
        )
        assert result.returncode == 0, f"STDERR: {result.stderr}"

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_gerar_py_cria_arquivos_esperados(self, tmp_path):
        subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(XML_REAL),
             "--out-dir", str(tmp_path),
             "--cert-dir", str(CERT_DIR)],
            capture_output=True
        )
        arquivos = list(tmp_path.glob("*"))
        nomes = [f.name for f in arquivos]

        assert any("certidao.pdf" in n for n in nomes)
        assert any("relatorio_tecnico.pdf" in n for n in nomes)
        assert any("_ASSINADA.pdf" in n for n in nomes)
        assert any("_ASSINADO.pdf" in n for n in nomes)
        assert any("resultado.json" in n for n in nomes)
        assert any("manifesto_" in n and n.endswith(".json") for n in nomes)

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_gerar_py_json_resultado_campos(self, tmp_path):
        subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(XML_REAL),
             "--out-dir", str(tmp_path),
             "--cert-dir", str(CERT_DIR)],
            capture_output=True
        )
        json_file = next(tmp_path.glob("*resultado.json"), None)
        assert json_file is not None

        data = json.loads(json_file.read_text(encoding="utf-8"))
        assert "execution_uuid" in data
        assert "certidao_numero" in data
        assert "codigo_publico_autenticidade" in data
        assert "resultado_final" in data
        assert data["resultado_final"] in ("APROVADO", "REPROVADO")
        assert "xml_sha256" in data
        assert "cert_sha256_assinado" in data
        assert "report_sha256_assinado" in data

        # UUID deve ser válido v4
        u = uuid.UUID(data["execution_uuid"], version=4)
        assert u.version == 4

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_gerar_py_manifesto_hashes_corretos(self, tmp_path):
        subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(XML_REAL),
             "--out-dir", str(tmp_path),
             "--cert-dir", str(CERT_DIR)],
            capture_output=True
        )
        manifesto_file = next(tmp_path.glob("manifesto_*.json"), None)
        assert manifesto_file is not None

        manifesto = json.loads(manifesto_file.read_text(encoding="utf-8"))

        # Verifica hash XML
        xml_sha = hashlib.sha256(XML_REAL.read_bytes()).hexdigest()
        assert manifesto["hashes"]["xml_fonte"] == xml_sha

        # Verifica hash certidão assinada
        cert_signed = next(tmp_path.glob("*_ASSINADA.pdf"), None)
        assert cert_signed is not None
        cert_sha = hashlib.sha256(cert_signed.read_bytes()).hexdigest()
        assert manifesto["hashes"]["certidao_pdf_assinada"] == cert_sha

    @pytest.mark.skipif(not XML_REAL.exists(), reason="XML real não encontrado")
    def test_gerar_py_sem_assinatura(self, tmp_path):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(XML_REAL),
             "--out-dir", str(tmp_path),
             "--cert-dir", str(CERT_DIR),
             "--sem-assinatura"],
            capture_output=True, text=True
        )
        assert result.returncode == 0
        arquivos = [f.name for f in tmp_path.glob("*")]
        assert not any("_ASSINADA.pdf" in n for n in arquivos)
        assert not any("_ASSINADO.pdf" in n for n in arquivos)

    def test_gerar_py_erro_xml_inexistente(self, tmp_path):
        result = subprocess.run(
            [sys.executable, str(PROJECT_ROOT / "gerar.py"),
             "--xml", str(tmp_path / "nao_existe.xml"),
             "--out-dir", str(tmp_path)],
            capture_output=True, text=True
        )
        assert result.returncode == 2
        assert "não encontrado" in result.stderr or "not found" in result.stderr.lower()
