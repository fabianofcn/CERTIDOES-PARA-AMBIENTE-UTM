#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import qrcode
from PIL import Image, ImageDraw, ImageFont
from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


# ---------------- core utils ----------------

def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def now_br() -> str:
    return datetime.now().strftime("%d/%m/%Y %H:%M:%S")

def make_cert_number(prefix: str = "BR-UTM-CERT") -> str:
    return f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}"

def make_public_code(cert_number: str, uss_id: str, xml_sha256: str) -> str:
    seed = f"{cert_number}|{uss_id}|{xml_sha256}"
    digest = hashlib.sha256(seed.encode("utf-8")).hexdigest().upper()
    return f"BRU-{digest[:6]}-{digest[6:12]}-{digest[12:18]}"

def decision_from_summary(summary: Dict[str, Any]) -> str:
    return "APROVADO" if int(summary.get("fail", 0)) == 0 else "REPROVADO"

def build_verification_url(base_url: str, cert_number: str, public_code: str) -> str:
    base_url = base_url.rstrip("/")
    return f"{base_url}/verificar?certidao={cert_number}&codigo={public_code}"

def short(text: str, n: int = 110) -> str:
    return text if len(text) <= n else text[: n - 3] + "..."

def convert_docx_to_pdf(docx_path: Path, pdf_path: Path) -> None:
    out_dir = pdf_path.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        "soffice",
        "--headless",
        "--convert-to", "pdf",
        "--outdir", str(out_dir),
        str(docx_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    expected = out_dir / (docx_path.stem + ".pdf")
    if proc.returncode != 0 or not expected.exists():
        raise RuntimeError(
            f"Falha ao converter DOCX em PDF.\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    if expected != pdf_path:
        if pdf_path.exists():
            pdf_path.unlink()
        expected.rename(pdf_path)


# ---------------- XML parser ----------------

def parse_robot_xml(xml_path: Path) -> Dict[str, Any]:
    tree = ET.parse(xml_path)
    root = tree.getroot()

    stats_total = root.find("./statistics/total/stat")
    summary = {
        "pass": int(stats_total.attrib.get("pass", 0)) if stats_total is not None else 0,
        "fail": int(stats_total.attrib.get("fail", 0)) if stats_total is not None else 0,
        "skip": int(stats_total.attrib.get("skip", 0)) if stats_total is not None else 0,
    }
    summary["total"] = summary["pass"] + summary["fail"] + summary["skip"]
    summary["status"] = "PASS" if summary["fail"] == 0 else "FAIL"

    first_suite = root.find("./suite/suite")
    suite_name = first_suite.attrib.get("name") if first_suite is not None else (
        root.find("./suite").attrib.get("name") if root.find("./suite") is not None else "Suite não identificada"
    )

    tests: List[Dict[str, Any]] = []
    for test in root.findall(".//test"):
        status = test.find("status")
        tests.append({
            "id": test.attrib.get("id"),
            "name": test.attrib.get("name", "Teste sem nome"),
            "status": status.attrib.get("status") if status is not None else "UNKNOWN",
            "elapsed": status.attrib.get("elapsed") if status is not None else "",
            "start": status.attrib.get("start") if status is not None else "",
            "message": (status.text or "").strip() if status is not None and status.text else "",
            "doc": (test.findtext("doc") or "").strip(),
        })

    return {
        "generator": root.attrib.get("generator", ""),
        "generated": root.attrib.get("generated", ""),
        "schema_version": root.attrib.get("schemaversion", ""),
        "suite_name": suite_name,
        "summary": summary,
        "tests": tests,
        "failed_tests": [t for t in tests if t["status"] == "FAIL"],
        "xml_sha256": sha256_file(xml_path),
        "xml_file": str(xml_path),
    }


# ---------------- Word helpers ----------------

def set_default_styles(doc: Document) -> None:
    section = doc.sections[0]
    section.top_margin = Cm(1.6)
    section.bottom_margin = Cm(1.7)
    section.left_margin = Cm(1.9)
    section.right_margin = Cm(1.9)

    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.3)

    for style_name in ("Heading 1", "Heading 2", "Heading 3"):
        if style_name in doc.styles:
            style = doc.styles[style_name]
            style.font.name = "Arial"
            style.font.bold = True
            style.font.color.rgb = RGBColor.from_string("123B63")
            if style_name == "Heading 1":
                style.font.size = Pt(13)
            elif style_name == "Heading 2":
                style.font.size = Pt(11.5)
            else:
                style.font.size = Pt(10.8)

def shade_cell(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)

def set_cell_text(cell, text: str, bold: bool = False, align: str = "left",
                  size: float = 9.6, color: Optional[str] = None):
    cell.text = ""
    p = cell.paragraphs[0]
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = p.add_run(text)
    run.bold = bold
    run.font.name = "Arial"
    run.font.size = Pt(size)
    if color:
        run.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER

def add_paragraph(container, text: str, *, bold=False, italic=False, size=10.3,
                  color: Optional[str]=None, align="left", after=4):
    p = container.add_paragraph()
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_after = Pt(after)
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.name = "Arial"
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return p

def add_section_title(doc: Document, title: str):
    p = doc.add_paragraph(style="Heading 1")
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(title)
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(12.5)

def add_key_value_table(doc: Document, items: List[tuple[str, str]], label_fill="F8FAFC"):
    table = doc.add_table(rows=0, cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    widths = [Cm(5.1), Cm(11.3)]
    for k, v in items:
        row = table.add_row().cells
        row[0].width = widths[0]
        row[1].width = widths[1]
        shade_cell(row[0], label_fill)
        set_cell_text(row[0], k, bold=True)
        set_cell_text(row[1], v)
    return table

def add_page_fields(paragraph):
    # "Página { PAGE } de { NUMPAGES }"
    def add_field_run(p, instr):
        fld_begin = OxmlElement('w:fldChar')
        fld_begin.set(qn('w:fldCharType'), 'begin')
        instr_text = OxmlElement('w:instrText')
        instr_text.set(qn('xml:space'), 'preserve')
        instr_text.text = instr
        fld_sep = OxmlElement('w:fldChar')
        fld_sep.set(qn('w:fldCharType'), 'separate')
        fld_end = OxmlElement('w:fldChar')
        fld_end.set(qn('w:fldCharType'), 'end')
        r = p.add_run()
        r._r.append(fld_begin)
        r._r.append(instr_text)
        r._r.append(fld_sep)
        r2 = p.add_run("1")
        r2._r.append(fld_end)

    paragraph.add_run("Página ")
    add_field_run(paragraph, " PAGE ")
    paragraph.add_run(" de ")
    add_field_run(paragraph, " NUMPAGES ")

def add_header_footer(doc: Document, cert_number: str, public_code: str, logo_path: Path):
    section = doc.sections[0]

    header = section.header
    hp = header.paragraphs[0]
    hp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    if logo_path.exists():
        rr = hp.add_run()
        rr.add_picture(str(logo_path), width=Cm(2.1))
        hp.add_run("  ")
    rt = hp.add_run("BR-UTM  •  Certificação de Conformidade USS")
    rt.bold = True
    rt.font.name = "Arial"
    rt.font.size = Pt(9.2)
    rt.font.color.rgb = RGBColor.from_string("123B63")

    footer = section.footer
    # left block
    fp = footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = fp.add_run(f"Certidão {cert_number}  •  Código {public_code}  •  ")
    r.font.name = "Arial"
    r.font.size = Pt(8.2)
    r.font.color.rgb = RGBColor.from_string("666666")
    add_page_fields(fp)


# ---------------- image assets ----------------

def find_font() -> str | None:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    return None

def generate_logo_png(path: Path):
    w, h = 900, 260
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    green = (18, 59, 99)
    cyan = (44, 150, 180)
    gray = (90, 90, 90)

    # emblem
    d.rounded_rectangle((18, 18, 190, 190), radius=28, fill=(236, 244, 248), outline=green, width=4)
    d.polygon([(70, 150), (105, 72), (140, 150)], fill=green)
    d.arc((55, 55, 155, 155), start=205, end=335, fill=cyan, width=8)
    d.ellipse((92, 95, 118, 121), fill=cyan)

    font_path = find_font()
    font_big = ImageFont.truetype(font_path, 72) if font_path else None
    font_med = ImageFont.truetype(font_path, 30) if font_path else None
    font_small = ImageFont.truetype(font_path, 24) if font_path else None

    d.text((220, 40), "BR-UTM", fill=green, font=font_big)
    d.text((222, 122), "Certificação e Evidência Digital de Conformidade USS", fill=gray, font=font_med)
    d.text((222, 168), "Sistema de emissão documental - ambiente institucional", fill=cyan, font=font_small)

    img.save(path)

def make_qr_png(text: str, out_path: Path):
    img = qrcode.make(text)
    img.save(out_path)
    return out_path


# ---------------- document builders ----------------

def add_status_seal(doc: Document, result: str):
    color_fill = "E8F5EC" if result == "APROVADO" else "FBE9E9"
    color_text = "0C5E2A" if result == "APROVADO" else "9E1B1B"

    t = doc.add_table(rows=1, cols=1)
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.style = "Table Grid"
    cell = t.rows[0].cells[0]
    shade_cell(cell, color_fill)
    set_cell_text(cell, f"SELO DE RESULTADO: {result}", bold=True, align="center", size=14.5, color=color_text)

def build_certificate_doc(
    parsed: Dict[str, Any],
    cert_docx: Path,
    logo_path: Path,
    qr_path: Path,
    cert_number: str,
    public_code: str,
    verification_url: str,
    uss_nome: str,
    uss_id: str,
    ambiente: str,
    escopo: str,
    norma_perfil: str,
    signed_pdf_sha256_text: str,
    execution_uuid: str = "",
):
    doc = Document()
    set_default_styles(doc)
    add_header_footer(doc, cert_number, public_code, logo_path)

    result = decision_from_summary(parsed["summary"])

    # Cover hero
    hero = doc.add_table(rows=1, cols=2)
    hero.alignment = WD_TABLE_ALIGNMENT.CENTER
    hero.style = "Table Grid"
    hero.autofit = False
    hero.rows[0].cells[0].width = Cm(12.3)
    hero.rows[0].cells[1].width = Cm(4.2)
    shade_cell(hero.rows[0].cells[0], "123B63")
    shade_cell(hero.rows[0].cells[1], "EAF2F8")

    p = hero.rows[0].cells[0].paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    r = p.add_run("CERTIDÃO OFICIAL DE CONFORMIDADE USS\nBR-UTM")
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(18)
    r.font.color.rgb = RGBColor.from_string("FFFFFF")

    p2 = hero.rows[0].cells[1].paragraphs[0]
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rr = p2.add_run()
    rr.add_picture(str(qr_path), width=Cm(3.0))

    doc.add_paragraph("")
    add_status_seal(doc, result)
    doc.add_paragraph("")

    add_key_value_table(doc, [
        ("UUID da execução", execution_uuid or "—"),
        ("Número da certidão", cert_number),
        ("Código público de autenticidade", public_code),
        ("USS avaliado", uss_nome),
        ("Identificador do USS", uss_id),
        ("Ambiente", ambiente),
        ("Escopo funcional", escopo),
        ("Norma / perfil", norma_perfil),
        ("Data de emissão", now_br()),
    ], label_fill="F1F5F9")

    add_section_title(doc, "1. Resultado consolidado")
    table = doc.add_table(rows=2, cols=5)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    headers = ["Total", "Aprovados", "Falhos", "Ignorados", "Status"]
    vals = [
        str(parsed["summary"]["total"]),
        str(parsed["summary"]["pass"]),
        str(parsed["summary"]["fail"]),
        str(parsed["summary"]["skip"]),
        parsed["summary"]["status"],
    ]
    widths = [Cm(3.1), Cm(3.1), Cm(3.1), Cm(3.1), Cm(3.1)]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].width = widths[i]
        shade_cell(table.rows[0].cells[i], "D9E8F5")
        set_cell_text(table.rows[0].cells[i], h, bold=True, align="center")
        set_cell_text(
            table.rows[1].cells[i],
            vals[i],
            bold=(i == 4),
            align="center",
            color=("0C5E2A" if vals[i] == "PASS" else "9E1B1B") if i == 4 else None,
            size=10.5,
        )

    add_section_title(doc, "2. Verificação pública e integridade")
    add_key_value_table(doc, [
        ("URL de verificação pública", verification_url),
        ("Hash SHA-256 do XML-fonte", parsed["xml_sha256"]),
        ("Hash do PDF assinado", signed_pdf_sha256_text),
    ])
    add_paragraph(doc,
                  "O QR code desta certidão aponta para a URL pública de verificação. "
                  "Após a assinatura digital institucional, o hash do PDF assinado deve ser registrado no repositório de auditoria.",
                  size=10.1, color="555555")

    add_section_title(doc, "3. Declaração")
    declaration = (
        "Com base na evidência técnica processada automaticamente a partir do relatório XML de testes USS, "
        f"o resultado desta avaliação é {result}. Esta certidão resume o resultado consolidado e deve ser lida "
        "em conjunto com o relatório técnico detalhado, quando aplicável."
    )
    add_paragraph(doc, declaration, size=10.5)

    add_section_title(doc, "4. Preparação para assinatura digital")
    add_key_value_table(doc, [
        ("Situação do arquivo", "Pronto para assinatura digital"),
        ("Formato recomendado", "PDF assinado em padrão PAdES"),
        ("Assinante institucional", "A definir pela autoridade emissora"),
        ("Observação", "Aplicar carimbo do tempo e registrar validação pós-assinatura"),
    ])

    cert_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(cert_docx))

def build_technical_report_doc(
    parsed: Dict[str, Any],
    report_docx: Path,
    logo_path: Path,
    cert_number: str,
    public_code: str,
    verification_url: str,
    uss_nome: str,
    uss_id: str,
    ambiente: str,
    escopo: str,
    norma_perfil: str,
    execution_uuid: str = "",
):
    doc = Document()
    set_default_styles(doc)
    add_header_footer(doc, cert_number, public_code, logo_path)

    cover = doc.add_table(rows=1, cols=2)
    cover.alignment = WD_TABLE_ALIGNMENT.CENTER
    cover.style = "Table Grid"
    cover.autofit = False
    cover.rows[0].cells[0].width = Cm(13.2)
    cover.rows[0].cells[1].width = Cm(3.3)
    shade_cell(cover.rows[0].cells[0], "0F2740")
    shade_cell(cover.rows[0].cells[1], "EDF2F7")

    p = cover.rows[0].cells[0].paragraphs[0]
    r = p.add_run("RELATÓRIO TÉCNICO DE AVALIAÇÃO USS\nBR-UTM")
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(17)
    r.font.color.rgb = RGBColor.from_string("FFFFFF")

    if logo_path.exists():
        p2 = cover.rows[0].cells[1].paragraphs[0]
        p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
        rr = p2.add_run()
        rr.add_picture(str(logo_path), width=Cm(2.5))

    doc.add_paragraph("")
    add_key_value_table(doc, [
        ("UUID da execução", execution_uuid or "—"),
        ("Número da certidão vinculada", cert_number),
        ("Código público", public_code),
        ("USS avaliado", uss_nome),
        ("Identificador do USS", uss_id),
        ("Ambiente", ambiente),
        ("Escopo", escopo),
        ("Norma / perfil", norma_perfil),
        ("Suíte de teste", parsed["suite_name"]),
        ("Ferramenta geradora", parsed["generator"]),
        ("Data/hora da evidência", parsed["generated"]),
        ("Arquivo-fonte", parsed["xml_file"]),
        ("Hash SHA-256 do XML", parsed["xml_sha256"]),
        ("URL de verificação pública", verification_url),
    ])

    add_section_title(doc, "1. Resultado consolidado")
    add_paragraph(doc,
                  f"Foram executados {parsed['summary']['total']} caso(s) de teste: "
                  f"{parsed['summary']['pass']} aprovado(s), {parsed['summary']['fail']} falho(s) "
                  f"e {parsed['summary']['skip']} ignorado(s). Status geral: {parsed['summary']['status']}.",
                  size=10.5)

    add_section_title(doc, "2. Resumo dos casos de teste")
    table = doc.add_table(rows=1, cols=4)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    widths = [Cm(8.2), Cm(2.1), Cm(2.1), Cm(3.3)]
    headers = ["Caso de teste", "Status", "Tempo", "Observação"]
    for i, h in enumerate(headers):
        table.rows[0].cells[i].width = widths[i]
        shade_cell(table.rows[0].cells[i], "D9E8F5")
        set_cell_text(table.rows[0].cells[i], h, bold=True, align="center")

    for t in parsed["tests"]:
        row = table.add_row().cells
        obs = t["message"] if t["message"] else t["doc"]
        obs = short(obs or "-", 95)
        vals = [t["name"], t["status"], t["elapsed"] or "-", obs]
        for i, v in enumerate(vals):
            row[i].width = widths[i]
            set_cell_text(
                row[i],
                str(v),
                align="center" if i in (1, 2) else "left",
                color="9E1B1B" if (i == 1 and str(v) == "FAIL") else None,
            )

    add_section_title(doc, "3. Falhas identificadas")
    if parsed["failed_tests"]:
        for idx, t in enumerate(parsed["failed_tests"], start=1):
            add_paragraph(doc, f"{idx}. {t['name']}", bold=True, color="9E1B1B")
            add_paragraph(doc, f"Motivo registrado: {t['message'] or 'Não informado'}", size=10.1)
    else:
        add_paragraph(doc, "Nenhuma falha identificada.", size=10.3)

    add_section_title(doc, "4. Conclusão técnica")
    result = decision_from_summary(parsed["summary"])
    add_paragraph(doc,
                  f"Com base no XML de evidência processado, a conclusão técnica automática é {result}. "
                  "Este relatório técnico serve como suporte à decisão administrativa e à emissão da certidão oficial.",
                  size=10.5)

    report_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(report_docx))


# ---------------- main flow ----------------

def create_dual_issue(
    xml_path: Path,
    cert_docx: Path,
    cert_pdf: Path,
    report_docx: Path,
    report_pdf: Path,
    out_json: Optional[Path],
    uss_nome: str,
    uss_id: str,
    ambiente: str,
    escopo: str,
    norma_perfil: str,
    certidao_numero: Optional[str],
    verification_base_url: str,
    signed_pdf_path: Optional[Path] = None,
    execution_uuid: str = "",
) -> Dict[str, Any]:
    parsed = parse_robot_xml(xml_path)
    cert_number = certidao_numero or make_cert_number()
    public_code = make_public_code(cert_number, uss_id, parsed["xml_sha256"])
    verification_url = build_verification_url(verification_base_url, cert_number, public_code)

    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        logo_path = td_path / "br_utm_logo.png"
        qr_path = td_path / "br_utm_qr.png"
        generate_logo_png(logo_path)
        make_qr_png(verification_url, qr_path)

        signed_pdf_sha256_text = "PENDENTE - preencher após assinatura digital"
        if signed_pdf_path and signed_pdf_path.exists():
            signed_pdf_sha256_text = sha256_file(signed_pdf_path)

        build_certificate_doc(
            parsed=parsed,
            cert_docx=cert_docx,
            logo_path=logo_path,
            qr_path=qr_path,
            cert_number=cert_number,
            public_code=public_code,
            verification_url=verification_url,
            uss_nome=uss_nome,
            uss_id=uss_id,
            ambiente=ambiente,
            escopo=escopo,
            norma_perfil=norma_perfil,
            signed_pdf_sha256_text=signed_pdf_sha256_text,
            execution_uuid=execution_uuid,
        )

        build_technical_report_doc(
            parsed=parsed,
            report_docx=report_docx,
            logo_path=logo_path,
            cert_number=cert_number,
            public_code=public_code,
            verification_url=verification_url,
            uss_nome=uss_nome,
            uss_id=uss_id,
            ambiente=ambiente,
            escopo=escopo,
            norma_perfil=norma_perfil,
            execution_uuid=execution_uuid,
        )

    convert_docx_to_pdf(cert_docx, cert_pdf)
    convert_docx_to_pdf(report_docx, report_pdf)

    result = {
        "execution_uuid": execution_uuid,
        "certidao_numero": cert_number,
        "codigo_publico_autenticidade": public_code,
        "verification_url": verification_url,
        "resultado_final": decision_from_summary(parsed["summary"]),
        "xml_sha256": parsed["xml_sha256"],
        "signed_pdf_sha256": sha256_file(signed_pdf_path) if signed_pdf_path and signed_pdf_path.exists() else None,
        "summary": parsed["summary"],
        "failed_tests": parsed["failed_tests"],
        "cert_docx": str(cert_docx),
        "cert_pdf": str(cert_pdf),
        "report_docx": str(report_docx),
        "report_pdf": str(report_pdf),
        "ready_for_signature": True,
        "dual_issue_mode": True,
    }
    if out_json:
        out_json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description="BR-UTM v4 - dupla emissão: certidão oficial + relatório técnico.")
    ap.add_argument("--xml", required=True)
    ap.add_argument("--cert-docx", required=True)
    ap.add_argument("--cert-pdf", required=True)
    ap.add_argument("--report-docx", required=True)
    ap.add_argument("--report-pdf", required=True)
    ap.add_argument("--out-json")
    ap.add_argument("--uss-nome", default="USS não informado")
    ap.add_argument("--uss-id", default="USS não informado")
    ap.add_argument("--ambiente", default="não informado")
    ap.add_argument("--escopo", default="não informado")
    ap.add_argument("--norma-perfil", default="ASTM F3548-21 / Planejamento de voo USS")
    ap.add_argument("--certidao-numero", default=None)
    ap.add_argument("--verification-base-url", default="https://br-utm.gov.br/certidoes")
    ap.add_argument("--signed-pdf", default=None)

    args = ap.parse_args()

    xml = Path(args.xml)
    if not xml.exists():
        print(f"Arquivo XML não encontrado: {xml}", file=sys.stderr)
        return 2

    result = create_dual_issue(
        xml_path=xml,
        cert_docx=Path(args.cert_docx),
        cert_pdf=Path(args.cert_pdf),
        report_docx=Path(args.report_docx),
        report_pdf=Path(args.report_pdf),
        out_json=Path(args.out_json) if args.out_json else None,
        uss_nome=args.uss_nome,
        uss_id=args.uss_id,
        ambiente=args.ambiente,
        escopo=args.escopo,
        norma_perfil=args.norma_perfil,
        certidao_numero=args.certidao_numero,
        verification_base_url=args.verification_base_url,
        signed_pdf_path=Path(args.signed_pdf) if args.signed_pdf else None,
    )

    print(f"Certidão PDF: {result['cert_pdf']}")
    print(f"Relatório técnico PDF: {result['report_pdf']}")
    print(f"Código público: {result['codigo_publico_autenticidade']}")
    print(f"URL de verificação: {result['verification_url']}")
    print(f"Resultado final: {result['resultado_final']}")
    print(f"Modo dupla emissão: {result['dual_issue_mode']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
