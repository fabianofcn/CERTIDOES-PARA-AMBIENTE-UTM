#!/usr/bin/env python3
"""
gerar_relatorio_status.py — Gera Relatório de Status de Implementação BR-UTM Lab (PDF).

Uso:
    python gerar_relatorio_status.py
    python gerar_relatorio_status.py --out outputs/relatorio_status.pdf
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from docx import Document
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

# ─────────────────────────────────────────────────────────────────────────────
# Dados do relatório
# ─────────────────────────────────────────────────────────────────────────────

FEATURES = [
    # (id, zona, descrição, status, pode_agora, dependencias, detalhe)
    # status: "done" | "partial" | "missing"
    # pode_agora: True/False (só relevante se status != "done")
    (1,  "BR-UTM Lab", "Leitura e parsing do XML (Robot Framework output.xml)",
     "done",    None,  None,
     "parse_robot_xml() em generate_br_utm_certidao_v4.py — extrai testes, summary, SHA-256, suite_name, generator."),

    (2,  "BR-UTM Lab", "Inputs do usuário: dados da empresa e do USS",
     "done",    None,  None,
     "Argumentos CLI em gerar.py: --uss-nome, --uss-id, --ambiente, --escopo, --norma-perfil. Valores padrão via config.yaml."),

    (3,  "BR-UTM Lab", "Motor central de geração de documentos (create_dual_issue)",
     "done",    None,  None,
     "Função create_dual_issue() orquestra todo o fluxo: parse → hash → certidão → relatório → PDF."),

    (4,  "BR-UTM Lab", "Adição de metadados da empresa nos documentos",
     "done",    None,  None,
     "build_certificate_doc() e build_technical_report_doc() inserem USS nome, ID, ambiente, escopo, norma nos documentos DOCX/PDF gerados."),

    (5,  "BR-UTM Lab", "Cálculo de hash SHA-256 do XML-fonte",
     "done",    None,  None,
     "sha256_file() calcula SHA-256 do output.xml. Hash registrado na certidão, no relatório técnico e no manifesto JSON."),

    (6,  "BR-UTM Lab", "Geração do Código Público de Autenticidade",
     "done",    None,  None,
     "make_public_code() gera SHA-256 composto de cert_number | uss_id | xml_sha256, formatado como BRU-XXXXXX-XXXXXX-XXXXXX."),

    (7,  "BR-UTM Lab", "Geração de URL pública de verificação com QR Code",
     "done",    None,  None,
     "build_verification_url() monta a URL. QR Code gerado com a biblioteca qrcode e embutido na certidão."),

    (8,  "BR-UTM Lab", "Geração de chave RSA + certificado X.509 auto-assinado",
     "done",    None,  None,
     "generate_self_signed_cert() em sign_pdf.py — RSA 2048 bits, certificado X.509 válido 10 anos, salvo em certs/signing_key.pem e certs/signing_cert.pem."),

    (9,  "BR-UTM Lab", "Assinatura digital PAdES nos PDFs (certidão e relatório)",
     "done",    None,  None,
     "sign_pdf() em sign_pdf.py usa pyhanko para assinar em padrão PAdES. Campo de assinatura inserido na primeira página. Retorna SHA-256 do PDF assinado."),

    (10, "BR-UTM Lab", "Assinatura criptográfica RSA do manifesto JSON",
     "done",    None,  None,
     "_sign_manifesto() em gerar.py assina o manifesto com RSA-PKCS1v15-SHA256. Assinatura registrada em hex no próprio JSON."),

    (11, "BR-UTM Lab", "Carimbo de Tempo TSA (ITI ICP-Brasil)",
     "partial", True,  ["Acesso à internet (http://timestamp.iti.gov.br)"],
     "TSA configurada em config.yaml (tsa_url). Fallback gracioso implementado: se inacessível, assina sem carimbo sem travar. Em ambiente com internet, carimbo RFC 3161 é embutido no PDF."),

    (12, "BR-UTM Lab", "Token de autenticação na chamada ao gerador",
     "done",    None,  None,
     "validate_token() em gerar.py compara --token com auth_token no config.yaml. Aborta com exit(3) se inválido. Token vazio desativa a verificação (acesso livre por padrão)."),

    (13, "BR-UTM Lab", "output2.xml — XML intermediário enriquecido com metadados",
     "done",    None,  None,
     "enrich_xml() em gerar.py insere elemento <br-utm-metadata> no XML original com: uss_nome, uss_id, ambiente, escopo, norma_perfil, execution_uuid e emitido_em. Salvo como {stem}_output2.xml em outputs/."),

    (14, "BR-UTM Lab", "BD Relatórios — persistência em banco de dados SQLite",
     "done",    None,  None,
     "Módulo db_reporter.py com SQLite (stdlib). Tabelas: certidoes e reprovacoes. Chamado ao final do passo 3 em gerar.py. CLI de consulta: python db_reporter.py --list | --cert | --codigo | --uuid."),

    (15, "Zona UTM",   "Checar Informações — endpoint de verificação de certidão",
     "done",    None,  None,
     "Módulo verifier.py com Flask. Endpoints: GET /verificar?certidao=&codigo= (valida autenticidade), GET /status/<cert_number> (status completo + dados reprovação), GET /certidoes (listagem admin). Inicia com: python verifier.py."),

    (16, "Zona UTM",   "Resultado REPROVADO — fluxo 'Software Inválido'",
     "done",    None,  None,
     "_build_reprovacao_notificacao() em gerar.py gera notificacao_reprovacao_<uuid>.json com: lista de não-conformidades, mensagem formal, próximos passos. Registrado em tabela reprovacoes do SQLite via register_reprovacao()."),

    (17, "Zona UTM",   "Resultado APROVADO — Selecionar Área DASA",
     "missing", False, ["URL da API DASA", "Credenciais/token DASA", "Mapeamento escopo → código de área DASA"],
     "Integração com sistema DASA não implementada. Requer informações externas: endpoint da API, método de autenticação e tabela de mapeamento de escopos para áreas DASA."),

    (18, "Zona UTM",   "Registro automático no portal BR-UTM",
     "partial", False, ["URL real da API do portal BR-UTM", "Credenciais de acesso à API"],
     "Código de integração existe em gerar.py (_register_portal). Porém portal_api_url está vazio no config.yaml pois o portal real não foi fornecido."),
]

# ─────────────────────────────────────────────────────────────────────────────
# Helpers de formatação
# ─────────────────────────────────────────────────────────────────────────────

C_DONE     = ("E8F5EC", "0C5E2A")   # fill, text
C_PARTIAL  = ("FFF8E1", "7B5800")
C_MISSING  = ("FDECEA", "9E1B1B")
C_TITLE    = "123B63"
C_DARK     = "0F2740"


def _shade(cell, fill: str):
    tc = cell._tc.get_or_add_tcPr()
    s = OxmlElement("w:shd")
    s.set(qn("w:fill"), fill)
    tc.append(s)


def _run(cell, text: str, bold=False, size=9.5, color: Optional[str] = None,
         align="left"):
    cell.text = ""
    p = cell.paragraphs[0]
    p.alignment = {"left": WD_ALIGN_PARAGRAPH.LEFT,
                   "center": WD_ALIGN_PARAGRAPH.CENTER}.get(align, WD_ALIGN_PARAGRAPH.LEFT)
    r = p.add_run(text)
    r.bold = bold
    r.font.name = "Arial"
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def _para(doc, text: str, bold=False, italic=False, size=10.3,
          color: Optional[str] = None, align="left", space_before=0, space_after=4):
    p = doc.add_paragraph()
    p.alignment = {"center": WD_ALIGN_PARAGRAPH.CENTER,
                   "right": WD_ALIGN_PARAGRAPH.RIGHT}.get(align, WD_ALIGN_PARAGRAPH.LEFT)
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    r = p.add_run(text)
    r.bold = bold
    r.italic = italic
    r.font.name = "Arial"
    r.font.size = Pt(size)
    if color:
        r.font.color.rgb = RGBColor.from_string(color)
    return p


def _section(doc, title: str, space_before=14):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(title)
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(12)
    r.font.color.rgb = RGBColor.from_string(C_TITLE)


def _subsection(doc, title: str):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(8)
    p.paragraph_format.space_after = Pt(3)
    r = p.add_run(title)
    r.bold = True
    r.font.name = "Arial"
    r.font.size = Pt(10.5)
    r.font.color.rgb = RGBColor.from_string(C_DARK)


# ─────────────────────────────────────────────────────────────────────────────
# Geração do documento
# ─────────────────────────────────────────────────────────────────────────────

def build_status_report(out_docx: Path):
    doc = Document()

    # Margens
    sec = doc.sections[0]
    sec.top_margin    = Cm(1.8)
    sec.bottom_margin = Cm(1.8)
    sec.left_margin   = Cm(2.0)
    sec.right_margin  = Cm(2.0)

    # Estilo base
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal.font.size = Pt(10.3)

    # ── Cabeçalho de capa ────────────────────────────────────────────────────
    hero = doc.add_table(rows=1, cols=1)
    hero.style = "Table Grid"
    hero.alignment = WD_TABLE_ALIGNMENT.CENTER
    hero.autofit = False
    hero.rows[0].cells[0].width = Cm(17.0)
    _shade(hero.rows[0].cells[0], C_DARK)
    cp = hero.rows[0].cells[0].paragraphs[0]
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cr = cp.add_run("BR-UTM LAB\nRELATÓRIO DE STATUS DE IMPLEMENTAÇÃO")
    cr.bold = True
    cr.font.name = "Arial"
    cr.font.size = Pt(15)
    cr.font.color.rgb = RGBColor.from_string("FFFFFF")

    doc.add_paragraph("")

    # Data / referência
    _para(doc, f"Data de emissão: {datetime.now().strftime('%d/%m/%Y %H:%M')}   |   "
               f"Versão: Fase 1 implementada   |   "
               f"Referência: generate_br_utm_certidao_v4.py + gerar.py + sign_pdf.py + db_reporter.py + verifier.py",
          size=9.0, color="666666", align="center")
    doc.add_paragraph("")

    # ── Cálculos de totais ───────────────────────────────────────────────────
    total   = len(FEATURES)
    done    = sum(1 for f in FEATURES if f[3] == "done")
    partial = sum(1 for f in FEATURES if f[3] == "partial")
    missing = sum(1 for f in FEATURES if f[3] == "missing")

    implemented_pct = round(done / total * 100, 1)
    partial_pct     = round(partial / total * 100, 1)
    missing_pct     = round(missing / total * 100, 1)

    # Pode implementar agora (partial ou missing com pode_agora=True e dependencias=None/vazia)
    pode_agora = [f for f in FEATURES if f[3] != "done" and f[4] is True and not f[5]]
    tem_dep    = [f for f in FEATURES if f[3] != "done" and (f[4] is False or f[5])]

    # ── 1. Visão Geral ───────────────────────────────────────────────────────
    _section(doc, "1. VISÃO GERAL — RESUMO EXECUTIVO")

    overview = doc.add_table(rows=4, cols=4)
    overview.style = "Table Grid"
    overview.alignment = WD_TABLE_ALIGNMENT.CENTER
    overview.autofit = False
    col_w = [Cm(4.5), Cm(3.5), Cm(3.5), Cm(5.0)]
    headers = ["Categoria", "Qtd. Features", "% do Total", "Situação"]
    for i, h in enumerate(headers):
        overview.rows[0].cells[i].width = col_w[i]
        _shade(overview.rows[0].cells[i], "1A3A5C")
        _run(overview.rows[0].cells[i], h, bold=True, size=9.5, color="FFFFFF", align="center")

    rows_data = [
        ("✅  Implementado",              str(done),    f"{implemented_pct}%", "Funcionando em produção",  C_DONE[0],    C_DONE[1]),
        ("⚠️  Parcialmente implementado", str(partial), f"{partial_pct}%",    "Código existe, limitações", C_PARTIAL[0], C_PARTIAL[1]),
        ("❌  Não implementado",           str(missing), f"{missing_pct}%",    "Ausente no código",         C_MISSING[0], C_MISSING[1]),
    ]
    for ri, (label, qty, pct, sit, fill, txt) in enumerate(rows_data, start=1):
        row = overview.rows[ri].cells
        for ci in range(4):
            row[ci].width = col_w[ci]
            _shade(row[ci], fill)
        _run(row[0], label, bold=True, size=9.5, color=txt)
        _run(row[1], qty,   bold=True, size=10.5, color=txt, align="center")
        _run(row[2], pct,   bold=True, size=10.5, color=txt, align="center")
        _run(row[3], sit,   size=9.0,  color=txt)

    doc.add_paragraph("")

    # Barra visual de progresso textual
    bar_filled = int(implemented_pct / 5)
    bar_partial = int(partial_pct / 5)
    bar_empty   = 20 - bar_filled - bar_partial
    bar = "█" * bar_filled + "▒" * bar_partial + "░" * bar_empty
    _para(doc, f"Progresso geral:  {bar}  {implemented_pct}% concluído  +  {partial_pct}% parcial",
          size=9.5, color="333333", align="center", space_after=2)
    _para(doc, f"Total de features mapeadas no diagrama: {total}  |  Referência: diagrama-exemplo-brutmlab.drawio",
          size=9.0, color="888888", align="center")

    # ── 2. Implementado ──────────────────────────────────────────────────────
    _section(doc, f"2. IMPLEMENTADO ({done}/{total} features — {implemented_pct}%)")
    _para(doc, "Todas as funcionalidades abaixo estão ativas e validadas na execução atual do sistema.",
          size=10.0, color="444444", space_after=6)

    t_done = doc.add_table(rows=1, cols=4)
    t_done.style = "Table Grid"
    t_done.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_done.autofit = False
    dw = [Cm(0.8), Cm(1.2), Cm(5.5), Cm(9.5)]
    for i, h in enumerate(["#", "Zona", "Feature", "Implementação / Arquivo"]):
        t_done.rows[0].cells[i].width = dw[i]
        _shade(t_done.rows[0].cells[i], "1D6A35")
        _run(t_done.rows[0].cells[i], h, bold=True, size=9.0, color="FFFFFF", align="center")

    for f in FEATURES:
        if f[3] != "done":
            continue
        row = t_done.add_row().cells
        for i in range(4):
            row[i].width = dw[i]
            _shade(row[i], "F0FAF3")
        _run(row[0], str(f[0]), size=9.0, align="center")
        _run(row[1], f[1], size=8.5)
        _run(row[2], f[2], bold=True, size=9.0)
        _run(row[3], f[6], size=8.5)

    # ── 3. Parcialmente implementado ─────────────────────────────────────────
    _section(doc, f"3. PARCIALMENTE IMPLEMENTADO ({partial}/{total} features — {partial_pct}%)")
    _para(doc, "Funcionalidades com código base presente, mas com limitações conhecidas ou dependência de contexto externo.",
          size=10.0, color="444444", space_after=6)

    t_part = doc.add_table(rows=1, cols=4)
    t_part.style = "Table Grid"
    t_part.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_part.autofit = False
    for i, h in enumerate(["#", "Zona", "Feature", "Limitação / Situação atual"]):
        t_part.rows[0].cells[i].width = dw[i]
        _shade(t_part.rows[0].cells[i], "8A6800")
        _run(t_part.rows[0].cells[i], h, bold=True, size=9.0, color="FFFFFF", align="center")

    for f in FEATURES:
        if f[3] != "partial":
            continue
        row = t_part.add_row().cells
        for i in range(4):
            row[i].width = dw[i]
            _shade(row[i], "FFFBF0")
        _run(row[0], str(f[0]), size=9.0, align="center")
        _run(row[1], f[1], size=8.5)
        _run(row[2], f[2], bold=True, size=9.0)
        _run(row[3], f[6], size=8.5)

    # ── 4. Não implementado ───────────────────────────────────────────────────
    _section(doc, f"4. NÃO IMPLEMENTADO ({missing}/{total} features — {missing_pct}%)")
    _para(doc, "Funcionalidades previstas no diagrama que não possuem código implementado.", size=10.0, color="444444", space_after=6)

    t_miss = doc.add_table(rows=1, cols=4)
    t_miss.style = "Table Grid"
    t_miss.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_miss.autofit = False
    for i, h in enumerate(["#", "Zona", "Feature", "Observação"]):
        t_miss.rows[0].cells[i].width = dw[i]
        _shade(t_miss.rows[0].cells[i], "8B1A1A")
        _run(t_miss.rows[0].cells[i], h, bold=True, size=9.0, color="FFFFFF", align="center")

    for f in FEATURES:
        if f[3] != "missing":
            continue
        row = t_miss.add_row().cells
        for i in range(4):
            row[i].width = dw[i]
            _shade(row[i], "FFF5F5")
        _run(row[0], str(f[0]), size=9.0, align="center")
        _run(row[1], f[1], size=8.5)
        _run(row[2], f[2], bold=True, size=9.0)
        _run(row[3], f[6], size=8.5)

    # ── 5. Pode implementar agora ─────────────────────────────────────────────
    if pode_agora:
        _section(doc, f"5. PODE IMPLEMENTAR AGORA — SEM DEPENDÊNCIAS EXTERNAS ({len(pode_agora)} features)")
        _para(doc, "Estas funcionalidades podem ser codificadas imediatamente usando apenas as bibliotecas já instaladas "
                   "no projeto. Nenhum dado externo, credencial ou API de terceiros é necessário.",
              size=10.0, color="444444", space_after=6)

        t_now = doc.add_table(rows=1, cols=3)
        t_now.style = "Table Grid"
        t_now.alignment = WD_TABLE_ALIGNMENT.CENTER
        t_now.autofit = False
        nw = [Cm(0.8), Cm(5.5), Cm(10.7)]
        for i, h in enumerate(["#", "Feature", "O que implementar"]):
            t_now.rows[0].cells[i].width = nw[i]
            _shade(t_now.rows[0].cells[i], "1A3A5C")
            _run(t_now.rows[0].cells[i], h, bold=True, size=9.0, color="FFFFFF", align="center")

        for f in pode_agora:
            row = t_now.add_row().cells
            for i in range(3):
                row[i].width = nw[i]
                _shade(row[i], "EFF6FF")
            _run(row[0], str(f[0]), size=9.0, align="center")
            _run(row[1], f[2], bold=True, size=9.0)
            _run(row[2], f[6], size=8.5)

        doc.add_paragraph("")
    else:
        _section(doc, "5. PODE IMPLEMENTAR AGORA — FASE 1 CONCLUÍDA ✅")
        _para(doc,
              "Todas as funcionalidades da Fase 1 foram implementadas com sucesso. "
              "Nenhuma feature pendente sem dependências externas.",
              size=10.0, color="0C5E2A", space_after=6)
        _para(doc,
              "Novos módulos criados nesta fase:\n"
              "  •  db_reporter.py    — persistência SQLite (tabelas certidoes + reprovacoes)\n"
              "  •  verifier.py       — servidor Flask com endpoints /verificar, /status, /certidoes\n"
              "Funções adicionadas em gerar.py:\n"
              "  •  validate_token()                — autenticação por token\n"
              "  •  enrich_xml()                    — geração de output2.xml\n"
              "  •  _build_reprovacao_notificacao() — fluxo formal REPROVADO",
              size=9.0, color="333333", space_after=4)

    doc.add_paragraph("")

    # ── 6. Tem dependências externas ─────────────────────────────────────────
    _section(doc, f"6. DEPENDÊNCIAS EXTERNAS — {len(tem_dep)} features bloqueadas ou condicionais")
    _para(doc, "Estas funcionalidades requerem informações, credenciais ou serviços externos ao projeto para serem implementadas.",
          size=10.0, color="444444", space_after=6)

    dep_detail = {
        11: [("Acesso à internet",               "URL: http://timestamp.iti.gov.br (ITI — gratuito, ICP-Brasil).\nJá configurado no config.yaml. Ativo quando a máquina tiver internet."),
             ("Sem custo monetário",              "Serviço público gratuito do ITI — Instituto Nacional de Tecnologia da Informação.")],
        17: [("URL da API DASA",                  "Endpoint da API do sistema DASA (não divulgado publicamente). Necessário contato com a equipe DASA/ANAC para obter."),
             ("Credenciais de autenticação DASA", "Token ou chave de API fornecida pela DASA após credenciamento."),
             ("Mapeamento escopo → área DASA",    "Tabela que associa each escopo funcional (ex: 'Planejamento de voo USS') ao código de área no sistema DASA.")],
        18: [("URL real da API do portal BR-UTM", "Campo portal_api_url em config.yaml está vazio. Necessário endereço real do portal governamental."),
             ("Credenciais de acesso",            "Token ou certificado para autenticar o registro automático de certidões no portal.")],
    }

    cert_detail = {
        "Certificado ICP-Brasil (produção)": [
            ("O que é",      "Certificado digital emitido por Autoridade Certificadora credenciada pelo ITI (ex: Serasa, Valid, Certisign)."),
            ("Custo",        "R$ 150–900 dependendo do tipo (e-CPF A1/A3, e-CNPJ) e da AC escolhida."),
            ("Situação atual","O projeto usa certificado auto-assinado gerado localmente (certs/signing_key.pem + signing_cert.pem). "
                              "Funcional para testes e apresentações. Para produção real com validade jurídica, é necessário o ICP-Brasil."),
            ("Alternativa",  "TSA do ITI (já configurado): adiciona carimbo de tempo com validade legal sem custo, mesmo com certificado auto-assinado."),
        ],
    }

    for f in tem_dep:
        _subsection(doc, f"Feature #{f[0]} — {f[2]}")
        if f[5]:
            for dep in f[5]:
                detail = ""
                if f[0] in dep_detail:
                    for d_name, d_text in dep_detail[f[0]]:
                        if dep in d_name or d_name in dep:
                            detail = d_text
                            break
                if not detail and f[0] in dep_detail:
                    for d_name, d_text in dep_detail[f[0]]:
                        detail = d_text
                        break
                detail = detail or f[6]

                t_dep = doc.add_table(rows=1, cols=2)
                t_dep.style = "Table Grid"
                t_dep.alignment = WD_TABLE_ALIGNMENT.CENTER
                t_dep.autofit = False
                t_dep.rows[0].cells[0].width = Cm(4.5)
                t_dep.rows[0].cells[1].width = Cm(12.5)
                _shade(t_dep.rows[0].cells[0], "F0E6FF")
                _shade(t_dep.rows[0].cells[1], "FAFAFA")
                _run(t_dep.rows[0].cells[0], f"Dependência:\n{dep}", bold=True, size=8.5, color="4A0080")
                _run(t_dep.rows[0].cells[1], detail, size=8.5)
                doc.add_paragraph("").paragraph_format.space_after = Pt(2)
        else:
            _para(doc, f[6], size=9.0, color="444444", space_after=4)

    # Certificado ICP-Brasil separado
    _subsection(doc, "Certificado ICP-Brasil — Contexto para Produção")
    for label, value in cert_detail["Certificado ICP-Brasil (produção)"]:
        t_icp = doc.add_table(rows=1, cols=2)
        t_icp.style = "Table Grid"
        t_icp.alignment = WD_TABLE_ALIGNMENT.CENTER
        t_icp.autofit = False
        t_icp.rows[0].cells[0].width = Cm(3.0)
        t_icp.rows[0].cells[1].width = Cm(14.0)
        _shade(t_icp.rows[0].cells[0], "EAF2FF")
        _shade(t_icp.rows[0].cells[1], "FAFAFA")
        _run(t_icp.rows[0].cells[0], label, bold=True, size=8.5, color="003070")
        _run(t_icp.rows[0].cells[1], value, size=8.5)
        doc.add_paragraph("").paragraph_format.space_after = Pt(2)

    # ── 7. Roadmap ────────────────────────────────────────────────────────────
    _section(doc, "7. ROADMAP SUGERIDO DE IMPLEMENTAÇÃO")

    roadmap = [
        ("Fase 1\n(Concluída)",  "SEM dependências externas",
         "✅ 1. Token de autenticação simples\n"
         "✅ 2. output2.xml enriquecido com metadados\n"
         "✅ 3. BD Relatórios (SQLite)\n"
         "✅ 4. Endpoint de verificação Flask (Zona UTM)\n"
         "✅ 5. Fluxo formal de Software Inválido",
         "EBF5EB", "0C5E2A"),
        ("Fase 2\n(Com internet)", "Requer acesso à internet",
         "6. TSA ITI (já configurado — ativar em ambiente com internet)\n"
         "   URL: http://timestamp.iti.gov.br — gratuito, sem custo",
         "FFF8E1", "7B5800"),
        ("Fase 3\n(Sob demanda)",  "Requer informações externas",
         "7. Registro no portal BR-UTM (aguardando URL da API)\n"
         "8. Integração DASA (aguardando URL + credenciais + mapeamento)",
         "FFF0F0", "8B1A1A"),
        ("Fase 4\n(Produção)",     "Investimento necessário",
         "9. Substituir certificado auto-assinado por ICP-Brasil\n"
         "   Custo estimado: R$ 150–900 conforme tipo e AC escolhida",
         "F0E6FF", "4A0080"),
    ]

    t_road = doc.add_table(rows=1, cols=3)
    t_road.style = "Table Grid"
    t_road.alignment = WD_TABLE_ALIGNMENT.CENTER
    t_road.autofit = False
    rw = [Cm(2.5), Cm(4.0), Cm(10.5)]
    for i, h in enumerate(["Fase", "Pré-requisito", "Ações"]):
        t_road.rows[0].cells[i].width = rw[i]
        _shade(t_road.rows[0].cells[i], C_DARK)
        _run(t_road.rows[0].cells[i], h, bold=True, size=9.5, color="FFFFFF", align="center")

    for fase, pre, acoes, fill, txt in roadmap:
        row = t_road.add_row().cells
        for i in range(3):
            row[i].width = rw[i]
            _shade(row[i], fill)
        _run(row[0], fase, bold=True, size=9.5, color=txt, align="center")
        _run(row[1], pre,  size=8.5, color=txt)
        _run(row[2], acoes, size=8.5, color=txt)

    doc.add_paragraph("")
    _para(doc,
          "Este relatório foi gerado automaticamente em " +
          datetime.now().strftime("%d/%m/%Y às %H:%M") +
          "  —  BR-UTM Lab v4  —  github.com/fabianofcn/br-utm-certidao",
          size=8.5, color="888888", align="center", space_before=10)

    out_docx.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(out_docx))


def convert_to_pdf(docx_path: Path, pdf_path: Path):
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["soffice", "--headless", "--convert-to", "pdf",
           "--outdir", str(pdf_path.parent), str(docx_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    expected = pdf_path.parent / (docx_path.stem + ".pdf")
    if proc.returncode != 0 or not expected.exists():
        raise RuntimeError(f"Falha na conversão PDF.\n{proc.stdout}\n{proc.stderr}")
    if expected != pdf_path:
        if pdf_path.exists():
            pdf_path.unlink()
        expected.rename(pdf_path)


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera Relatório de Status de Implementação BR-UTM Lab")
    ap.add_argument("--out", default="outputs/RELATORIO_STATUS_IMPLEMENTACAO.pdf",
                    help="Caminho do PDF de saída (default: outputs/RELATORIO_STATUS_IMPLEMENTACAO.pdf)")
    args = ap.parse_args()

    pdf_path  = Path(args.out)
    docx_path = pdf_path.with_suffix(".docx")

    print("[ 1/2 ] Gerando documento DOCX...")
    with tempfile.TemporaryDirectory() as td:
        tmp_docx = Path(td) / docx_path.name
        build_status_report(tmp_docx)
        tmp_docx.replace(docx_path) if docx_path.parent == tmp_docx.parent else None
        build_status_report(docx_path)

    print("[ 1/2 ] DOCX salvo em:", docx_path)
    print("[ 2/2 ] Convertendo para PDF...")
    convert_to_pdf(docx_path, pdf_path)
    print("[ OK ] PDF gerado em:", pdf_path.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
