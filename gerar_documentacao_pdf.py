"""
gerar_documentacao_pdf.py - Generates a technical PDF document explaining
the crypto_demo.py educational demonstration and the cryptography package.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    HRFlowable,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# Color palette
# ---------------------------------------------------------------------------
NAVY       = colors.HexColor("#0D2B55")
BLUE       = colors.HexColor("#1565C0")
LIGHT_BLUE = colors.HexColor("#E3F0FF")
TEAL       = colors.HexColor("#006D77")
GREEN      = colors.HexColor("#1B5E20")
GREEN_BG   = colors.HexColor("#E8F5E9")
ORANGE     = colors.HexColor("#E65100")
ORANGE_BG  = colors.HexColor("#FFF3E0")
RED        = colors.HexColor("#B71C1C")
RED_BG     = colors.HexColor("#FFEBEE")
GRAY_DARK  = colors.HexColor("#37474F")
GRAY_MID   = colors.HexColor("#607D8B")
GRAY_LIGHT = colors.HexColor("#ECEFF1")
WHITE      = colors.white
BLACK      = colors.black

PAGE_W, PAGE_H = A4
MARGIN = 2.0 * cm


# ---------------------------------------------------------------------------
# Style factory
# ---------------------------------------------------------------------------
def build_styles() -> dict:
    base = getSampleStyleSheet()

    def S(name, **kw):
        return ParagraphStyle(name, **kw)

    return {
        "cover_title": S("cover_title",
            fontName="Helvetica-Bold", fontSize=24, leading=30,
            textColor=WHITE, alignment=TA_CENTER, spaceAfter=6),
        "cover_subtitle": S("cover_subtitle",
            fontName="Helvetica", fontSize=13, leading=18,
            textColor=colors.HexColor("#CFE2FF"), alignment=TA_CENTER, spaceAfter=4),
        "cover_meta": S("cover_meta",
            fontName="Helvetica", fontSize=10, leading=14,
            textColor=colors.HexColor("#90CAF9"), alignment=TA_CENTER),

        "section": S("section",
            fontName="Helvetica-Bold", fontSize=14, leading=18,
            textColor=WHITE, spaceBefore=14, spaceAfter=6,
            backColor=NAVY, borderPad=6,
            leftIndent=-MARGIN + 0.5*cm, rightIndent=-MARGIN + 0.5*cm),

        "subsection": S("subsection",
            fontName="Helvetica-Bold", fontSize=11, leading=15,
            textColor=NAVY, spaceBefore=10, spaceAfter=4,
            borderPad=2),

        "body": S("body",
            fontName="Helvetica", fontSize=10, leading=15,
            textColor=GRAY_DARK, alignment=TA_JUSTIFY, spaceAfter=6),

        "body_bold": S("body_bold",
            fontName="Helvetica-Bold", fontSize=10, leading=15,
            textColor=GRAY_DARK, spaceAfter=4),

        "bullet": S("bullet",
            fontName="Helvetica", fontSize=10, leading=14,
            textColor=GRAY_DARK, leftIndent=16, bulletIndent=4,
            spaceAfter=3),

        "code": S("code",
            fontName="Courier", fontSize=9, leading=13,
            textColor=colors.HexColor("#1A237E"),
            backColor=colors.HexColor("#F3F4FF"),
            borderPad=6, spaceAfter=6,
            leftIndent=8, rightIndent=8),

        "code_comment": S("code_comment",
            fontName="Courier-Oblique", fontSize=9, leading=13,
            textColor=colors.HexColor("#4CAF50"),
            backColor=colors.HexColor("#F3F4FF"),
            borderPad=6, spaceAfter=2,
            leftIndent=8, rightIndent=8),

        "note": S("note",
            fontName="Helvetica-Oblique", fontSize=9, leading=13,
            textColor=TEAL, leftIndent=12, spaceAfter=4),

        "step_label": S("step_label",
            fontName="Helvetica-Bold", fontSize=12, leading=16,
            textColor=WHITE, alignment=TA_CENTER),

        "footer": S("footer",
            fontName="Helvetica", fontSize=8, leading=10,
            textColor=GRAY_MID, alignment=TA_CENTER),

        "math": S("math",
            fontName="Courier-Bold", fontSize=10, leading=14,
            textColor=colors.HexColor("#4A148C"),
            backColor=colors.HexColor("#F3E5F5"),
            borderPad=5, alignment=TA_CENTER, spaceAfter=6),
    }


# ---------------------------------------------------------------------------
# Page template (header + footer)
# ---------------------------------------------------------------------------
def on_page(canvas, doc):
    canvas.saveState()
    w, h = A4

    # Top bar
    canvas.setFillColor(NAVY)
    canvas.rect(0, h - 1.1*cm, w, 1.1*cm, fill=1, stroke=0)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.setFillColor(WHITE)
    canvas.drawString(MARGIN, h - 0.72*cm, "BR-UTM  |  Demonstração de Criptografia Assimétrica RSA")
    canvas.drawRightString(w - MARGIN, h - 0.72*cm, "ICEA — Instituto de Controle do Espaço Aéreo")

    # Bottom bar
    canvas.setFillColor(GRAY_LIGHT)
    canvas.rect(0, 0, w, 0.9*cm, fill=1, stroke=0)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(GRAY_MID)
    canvas.drawCentredString(w / 2, 0.32*cm,
        f"Página {doc.page}  —  Gerado em {datetime.now(timezone.utc).strftime('%d/%m/%Y')}  —  Uso interno ICEA")

    canvas.restoreState()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def hr(styles) -> HRFlowable:
    return HRFlowable(width="100%", thickness=1, color=LIGHT_BLUE, spaceAfter=6, spaceBefore=2)


def step_box(number: int, title: str, styles: dict) -> Table:
    """Renders a colored step header box."""
    label = Paragraph(f"PASSO {number}", styles["step_label"])
    title_p = Paragraph(title, ParagraphStyle("st",
        fontName="Helvetica-Bold", fontSize=11, leading=14,
        textColor=WHITE, alignment=TA_CENTER))
    t = Table([[label, title_p]], colWidths=[2.8*cm, PAGE_W - 2*MARGIN - 2.8*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, 0), TEAL),
        ("BACKGROUND", (1, 0), (1, 0), BLUE),
        ("VALIGN",     (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING",   (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 6),
        ("ROUNDEDCORNERS", [4, 4, 4, 4]),
    ]))
    return t


def info_table(rows: list[tuple[str, str]], styles: dict) -> Table:
    """Two-column info table: label | value."""
    data = []
    for label, value in rows:
        lp = Paragraph(f"<b>{label}</b>", styles["body"])
        vp = Paragraph(value, styles["body"])
        data.append([lp, vp])
    t = Table(data, colWidths=[4.5*cm, PAGE_W - 2*MARGIN - 4.5*cm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_BLUE),
        ("BACKGROUND", (1, 0), (1, -1), WHITE),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [LIGHT_BLUE, WHITE]),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#B0BEC5")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def colored_box(text: str, bg: colors.Color, text_color: colors.Color, styles: dict) -> Table:
    p = Paragraph(text, ParagraphStyle("cb",
        fontName="Helvetica", fontSize=10, leading=14,
        textColor=text_color, leftIndent=4))
    t = Table([[p]], colWidths=[PAGE_W - 2*MARGIN])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), bg),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("ROUNDEDCORNERS", [4, 4, 4, 4]),
    ]))
    return t


# ---------------------------------------------------------------------------
# Content builders
# ---------------------------------------------------------------------------
def build_cover(styles: dict) -> list:
    story = []

    # Full-page cover block via a table
    cover_content = [
        Spacer(1, 3.5*cm),
        Paragraph("🔐 Assinatura Digital RSA", styles["cover_title"]),
        Spacer(1, 0.3*cm),
        Paragraph("Demonstração Educacional Passo a Passo", styles["cover_subtitle"]),
        Spacer(1, 0.8*cm),
        HRFlowable(width="60%", thickness=1, color=colors.HexColor("#64B5F6"),
                   hAlign="CENTER", spaceAfter=0.8*cm),
        Paragraph("Sistema BR-UTM — Gerenciamento do Espaço Aéreo para Drones", styles["cover_subtitle"]),
        Spacer(1, 0.4*cm),
        Paragraph("ICEA — Instituto de Controle do Espaço Aéreo", styles["cover_meta"]),
        Spacer(1, 0.2*cm),
        Paragraph(f"Data de geração: {datetime.now(timezone.utc).strftime('%d/%m/%Y')}", styles["cover_meta"]),
        Spacer(1, 2.0*cm),
        Paragraph(
            "Este documento descreve o funcionamento técnico do script "
            "<b>crypto_demo.py</b>, que demonstra, em 6 passos didáticos, "
            "todo o processo de assinatura digital de um arquivo XML usando "
            "criptografia assimétrica RSA — da geração das chaves até a "
            "detecção de adulteração.",
            ParagraphStyle("cover_body",
                fontName="Helvetica", fontSize=11, leading=17,
                textColor=colors.HexColor("#CFE2FF"),
                alignment=TA_CENTER, leftIndent=2*cm, rightIndent=2*cm)
        ),
    ]

    t = Table([[col] for col in cover_content],
              colWidths=[PAGE_W - 2*MARGIN])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 1.5*cm),
        ("RIGHTPADDING", (0, 0), (-1, -1), 1.5*cm),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))

    story.append(t)
    story.append(PageBreak())
    return story


def build_intro(styles: dict) -> list:
    story = []
    story.append(Paragraph("1. Visão Geral", styles["section"]))
    story.append(Spacer(1, 0.3*cm))

    story.append(Paragraph(
        "O script <b>crypto_demo.py</b> é uma aplicação educacional independente que demonstra, "
        "de forma visual e detalhada no terminal, como funciona a assinatura digital de documentos "
        "usando criptografia assimétrica RSA. Ele foi criado para o contexto do projeto BR-UTM "
        "do ICEA, utilizando arquivos XML de resultado de testes do sistema de gerenciamento de "
        "drones como objeto de demonstração.",
        styles["body"]))

    story.append(Paragraph(
        "O script não depende de nenhum outro arquivo do projeto — é completamente auto-contido. "
        "Utiliza apenas a biblioteca padrão do Python e o pacote <b>cryptography</b>, que já estava "
        "instalado como dependência do projeto original.",
        styles["body"]))

    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("Como executar", styles["subsection"]))
    story.append(Paragraph("Modo normal (documento autêntico, com pausas interativas):", styles["body_bold"]))
    story.append(Paragraph(
        'python crypto_demo.py --xml inputs/output.xml',
        styles["code"]))

    story.append(Paragraph("Simulação de adulteração:", styles["body_bold"]))
    story.append(Paragraph(
        'python crypto_demo.py --xml inputs/output.xml --tamper',
        styles["code"]))

    story.append(Paragraph("Execução automática sem pausas:", styles["body_bold"]))
    story.append(Paragraph(
        'python crypto_demo.py --xml inputs/output.xml --no-pause',
        styles["code"]))

    story.append(Paragraph("Via launcher PowerShell:", styles["body_bold"]))
    story.append(Paragraph(
        '.\\run_crypto_demo.ps1\n'
        '.\\run_crypto_demo.ps1 -Tamper\n'
        '.\\run_crypto_demo.ps1 -NoPause',
        styles["code"]))

    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("Arquivos gerados pela demonstração", styles["subsection"]))
    rows = [
        ("certs/demo/demo_private_key.pem", "Chave privada RSA 2048-bit (formato PEM)"),
        ("certs/demo/demo_public_key.pem",  "Chave pública RSA (formato PEM, distribuível)"),
        ("outputs/demo/demo_manifesto.json","Manifesto JSON com hash + assinatura digital"),
        ("outputs/demo/output_adulterado.xml","Cópia adulterada do XML (apenas no modo --tamper)"),
    ]
    story.append(info_table(rows, styles))
    story.append(Spacer(1, 0.4*cm))
    return story


def build_steps(styles: dict) -> list:
    story = []
    story.append(Paragraph("2. Os 6 Passos da Demonstração", styles["section"]))
    story.append(Spacer(1, 0.3*cm))

    # ── PASSO 1 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(1, "GERAÇÃO DO PAR DE CHAVES RSA", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "O primeiro passo gera o par de chaves criptográficas RSA com 2048 bits. "
            "Este é o alicerce de todo o processo — sem as chaves, nada do que se segue "
            "é possível.",
            styles["body"]),
        Paragraph("<b>Parâmetros utilizados:</b>", styles["body_bold"]),
    ]))

    story.append(info_table([
        ("Algoritmo",  "RSA — Rivest–Shamir–Adleman (1977)"),
        ("Tamanho",    "2048 bits — equivale a um número primo de 617 dígitos decimais"),
        ("Expoente e", "65537 — número primo de Fermat (F4), padrão da indústria"),
        ("Arquivos",   "demo_private_key.pem  /  demo_public_key.pem"),
    ], styles))
    story.append(Spacer(1, 0.2*cm))

    story.append(Paragraph("<b>Estrutura interna da chave RSA:</b>", styles["body_bold"]))
    story.append(Paragraph(
        "n  =  p × q          (módulo público — centenas de dígitos)\n"
        "e  =  65537          (expoente público — incorporado na chave pública)\n"
        "d  =  e⁻¹ mod φ(n)  (expoente privado — calculado a partir de p e q)\n"
        "p, q                 (fatores primos secretos — destruídos após o cálculo)",
        styles["code"]))

    story.append(colored_box(
        "⚠  A chave PRIVADA nunca deve sair do servidor que emitiu o documento. "
        "A chave PÚBLICA pode — e deve — ser distribuída livremente para quem quiser verificar.",
        ORANGE_BG, ORANGE, styles))
    story.append(Spacer(1, 0.4*cm))

    # ── PASSO 2 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(2, "LEITURA E HASH DO ARQUIVO XML", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "O arquivo XML é lido integralmente e seu conteúdo passa pela função de hash "
            "SHA-256, que produz uma 'impressão digital' única de 256 bits (64 caracteres hexadecimais).",
            styles["body"]),
    ]))

    story.append(Paragraph("<b>Por que usar hash e não assinar o arquivo diretamente?</b>", styles["body_bold"]))
    for item in [
        "O XML pode ter megabytes; o hash sempre tem apenas 32 bytes — muito mais eficiente.",
        "A operação RSA trabalha com números do mesmo tamanho da chave (2048 bits = 256 bytes).",
        "O hash SHA-256 é resistente a colisões: é computacionalmente impossível criar dois "
        "arquivos diferentes que produzam o mesmo hash.",
    ]:
        story.append(Paragraph(f"• {item}", styles["bullet"]))

    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("<b>Propriedade do efeito avalanche:</b>", styles["body_bold"]))
    story.append(colored_box(
        "Alterar um único byte no XML — por exemplo, trocar 'FAIL' por 'PASS' — "
        "produz um hash SHA-256 completamente diferente. Na demonstração, apenas 3% dos "
        "caracteres do hash original coincidem com o hash do arquivo adulterado.",
        ORANGE_BG, ORANGE, styles))
    story.append(Spacer(1, 0.4*cm))

    # ── PASSO 3 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(3, "ASSINATURA DIGITAL COM A CHAVE PRIVADA", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "A assinatura digital é calculada aplicando a operação matemática RSA sobre o hash "
            "do arquivo, usando a chave privada. O resultado é uma sequência de 256 bytes que "
            "só pode ser produzida por quem possui a chave privada.",
            styles["body"]),
    ]))

    story.append(Paragraph("<b>A operação matemática:</b>", styles["body_bold"]))
    story.append(Paragraph(
        "assinatura  =  hash ^ d  mod  n",
        styles["math"]))
    story.append(Paragraph(
        "Onde <b>d</b> é o expoente privado e <b>n</b> é o módulo RSA. "
        "Esta operação é computacionalmente simples para quem tem <b>d</b>, mas "
        "impossível de reproduzir sem ele.",
        styles["body"]))

    story.append(info_table([
        ("Esquema",  "PKCS#1 v1.5 (RSA-PKCS1v15) — padrão amplamente suportado"),
        ("Hash",     "SHA-256 — entrada de 32 bytes"),
        ("Saída",    "256 bytes (2048 bits — exatamente o tamanho do módulo RSA)"),
        ("Tempo",    "Tipicamente 2–5 ms em hardware moderno"),
    ], styles))
    story.append(Spacer(1, 0.4*cm))

    # ── PASSO 4 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(4, "GERAÇÃO DO MANIFESTO DE RASTREABILIDADE", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "O manifesto é um arquivo JSON que reúne todos os elementos necessários para "
            "verificar a autenticidade do documento em qualquer momento futuro. É o "
            "'envelope lacrado' da demonstração.",
            styles["body"]),
    ]))

    story.append(Paragraph("<b>Estrutura do manifesto JSON:</b>", styles["body_bold"]))
    story.append(Paragraph(
        '{\n'
        '  "schema":              "br-utm-crypto-demo/v1",\n'
        '  "emitido_em":          "2026-03-31T12:30:35+00:00",\n'
        '  "arquivo_xml":         "output.xml",\n'
        '  "xml_tamanho_bytes":   51144,\n'
        '  "hash_algoritmo":      "SHA-256",\n'
        '  "hash_xml":            "74703b16a2c0e1e73964...   (64 chars)",\n'
        '  "assinatura": {\n'
        '    "algoritmo":         "RSA-PKCS1v15-SHA256",\n'
        '    "chave_publica":     "demo_public_key.pem",\n'
        '    "assinatura_hex":    "44a58f11effc51de...      (512 chars = 256 bytes)",\n'
        '    "tamanho_bytes":     256\n'
        '  }\n'
        '}',
        styles["code"]))

    story.append(colored_box(
        "✔  O manifesto + a chave pública = tudo que o verificador precisa. "
        "Não é necessário ter a chave privada nem o arquivo XML original para verificar a assinatura.",
        GREEN_BG, GREEN, styles))
    story.append(Spacer(1, 0.4*cm))

    # ── PASSO 5 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(5, "SIMULAÇÃO DE ADULTERAÇÃO (modo --tamper)", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "Neste passo opcional, o script cria uma cópia adulterada do XML — como se um "
            "adversário tivesse modificado um resultado de teste. Isso demonstra a capacidade "
            "de detecção do sistema.",
            styles["body"]),
    ]))

    story.append(Paragraph("<b>O que é alterado:</b>", styles["body_bold"]))
    story.append(Paragraph(
        "O script substitui a primeira ocorrência de 'FAIL' por 'PASS' no XML.\n"
        "Se não encontrar 'FAIL', insere um espaço no meio do arquivo — qualquer\n"
        "alteração, por menor que seja, é suficiente para invalidar o hash.",
        styles["code"]))

    story.append(Paragraph("<b>Resultado observado na demonstração:</b>", styles["body_bold"]))
    story.append(info_table([
        ("Hash original",   "74703b16a2c0e1e739640b29e385eb76... (SHA-256 do XML original)"),
        ("Hash adulterado", "5c64374c1761f26ed34b38820c92b4b9... (SHA-256 do XML adulterado)"),
        ("Caracteres iguais", "2 de 64 (3%) — hashes completamente diferentes"),
    ], styles))

    story.append(colored_box(
        "⚠  Mesmo alterando apenas 1 byte em um arquivo de 51.144 bytes, "
        "o hash SHA-256 muda em 97% dos seus caracteres — esse é o efeito avalanche.",
        ORANGE_BG, ORANGE, styles))
    story.append(Spacer(1, 0.4*cm))

    # ── PASSO 6 ──────────────────────────────────────────────────────────
    story.append(KeepTogether([
        step_box(6, "VERIFICAÇÃO DA AUTENTICIDADE", styles),
        Spacer(1, 0.25*cm),
        Paragraph(
            "A verificação usa apenas a chave pública para confirmar se o documento é autêntico. "
            "Este é o passo que qualquer receptor do documento pode realizar, sem precisar da "
            "chave privada.",
            styles["body"]),
    ]))

    story.append(Paragraph("<b>Sequência de verificação:</b>", styles["body_bold"]))
    steps_verif = [
        ("1", "Carregar a chave PÚBLICA do arquivo .pem"),
        ("2", "Ler o manifesto JSON e extrair: hash_registrado + assinatura_hex"),
        ("3", "Calcular SHA-256 do arquivo a verificar"),
        ("4", "Aplicar a operação inversa: hash_recuperado = assinatura^e mod n"),
        ("5", "Comparar hash_recuperado com hash_calculado no passo 3"),
        ("6", "Se iguais → AUTÊNTICO    /    Se diferentes → ADULTERADO"),
    ]
    for num, desc in steps_verif:
        p_num  = Paragraph(f"<b>{num}</b>", ParagraphStyle("n",
            fontName="Helvetica-Bold", fontSize=10, textColor=WHITE,
            alignment=TA_CENTER, leading=14))
        p_desc = Paragraph(desc, styles["body"])
        t = Table([[p_num, p_desc]], colWidths=[0.7*cm, PAGE_W - 2*MARGIN - 0.7*cm])
        bg = BLUE if num != "6" else TEAL
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), bg),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#B0BEC5")),
        ]))
        story.append(t)

    story.append(Spacer(1, 0.25*cm))
    story.append(Paragraph("<b>A operação matemática de verificação:</b>", styles["body_bold"]))
    story.append(Paragraph(
        "hash_recuperado  =  assinatura ^ e  mod  n",
        styles["math"]))
    story.append(Paragraph(
        "A propriedade fundamental do RSA garante: (hash^d)^e mod n = hash. "
        "Se o hash recuperado coincidir com o hash do arquivo atual, "
        "a assinatura é válida.",
        styles["body"]))

    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("<b>Resultado — Documento autêntico:</b>", styles["body_bold"]))
    story.append(colored_box(
        "✔  DOCUMENTO AUTÊNTICO E ÍNTEGRO\n"
        "A assinatura RSA é matematicamente válida.\n"
        "O hash do arquivo bate com o manifesto assinado.\n"
        "O arquivo não foi modificado desde a assinatura.",
        GREEN_BG, GREEN, styles))

    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("<b>Resultado — Adulteração detectada:</b>", styles["body_bold"]))
    story.append(colored_box(
        "✘  ADULTERAÇÃO DETECTADA!\n"
        "O hash do arquivo DIFERE do hash no manifesto.\n"
        "O arquivo foi modificado após a assinatura.\n"
        "A assinatura RSA do hash original pode ser válida, mas o arquivo atual não confere.",
        RED_BG, RED, styles))

    story.append(Spacer(1, 0.4*cm))
    return story


def build_math(styles: dict) -> list:
    story = []
    story.append(Paragraph("3. A Matemática do RSA (simplificada)", styles["section"]))
    story.append(Spacer(1, 0.3*cm))

    story.append(Paragraph(
        "Abaixo está a explicação dos fundamentos matemáticos que tornam o RSA seguro, "
        "apresentada de forma acessível sem abrir mão do rigor técnico.",
        styles["body"]))

    story.append(Paragraph("Por que funciona:", styles["subsection"]))
    story.append(Paragraph(
        "ASSINAR   →   s  =  hash ^ d  mod  n\n"
        "VERIFICAR →   h  =  s ^ e    mod  n\n\n"
        "Se h  ==  SHA256(arquivo)  →  assinatura válida",
        styles["math"]))

    story.append(Paragraph(
        "A identidade (hash^d)^e mod n = hash segue do Teorema de Euler: "
        "a^φ(n) ≡ 1 (mod n) para todo a coprimo com n. "
        "Como d×e ≡ 1 (mod φ(n)), temos hash^(d×e) mod n = hash.",
        styles["body"]))

    story.append(Paragraph("Por que é seguro:", styles["subsection"]))
    for item in [
        "Calcular <b>d</b> a partir de <b>e</b> e <b>n</b> exige fatorar <b>n</b> em p×q.",
        "Para n de 2048 bits, fatorar levaria aproximadamente 10²⁸ anos com os melhores "
        "algoritmos clássicos conhecidos (GNFS — General Number Field Sieve).",
        "Computadores quânticos (algoritmo de Shor) poderiam quebrar o RSA 2048 em horas, "
        "mas ainda não existem em escala prática para isso. Para o futuro, o padrão NIST "
        "recomenda migrar para algoritmos pós-quânticos (CRYSTALS-Dilithium, FALCON).",
    ]:
        story.append(Paragraph(f"• {item}", styles["bullet"]))

    story.append(Spacer(1, 0.4*cm))
    return story


def build_cryptography_package(styles: dict) -> list:
    story = []
    story.append(Paragraph("4. O Pacote 'cryptography'", styles["section"]))
    story.append(Spacer(1, 0.3*cm))

    story.append(Paragraph(
        "O pacote <b>cryptography</b> é uma biblioteca Python de código aberto que implementa "
        "os algoritmos criptográficos usados na demonstração. Ele não é parte do projeto BR-UTM "
        "— é uma ferramenta externa, como uma 'calculadora científica matemática' para operações "
        "criptográficas.",
        styles["body"]))

    story.append(info_table([
        ("Nome",        "cryptography"),
        ("Versão usada","46.0.5"),
        ("Mantenedor",  "Python Cryptographic Authority (PyCA) — comunidade open-source"),
        ("Repositório", "https://github.com/pyca/cryptography"),
        ("Licença",     "Apache 2.0 / BSD — uso livre, inclusive comercial"),
        ("Instalação",  "pip install cryptography"),
        ("Dependência", "Já listada no requirements.txt do projeto BR-UTM"),
    ], styles))

    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("O que o crypto_demo.py usa dela:", styles["subsection"]))

    rows = [
        ("rsa.generate_private_key()",
         "Gera os dois números primos gigantes (p e q) e calcula n, e, d — o par de chaves completo"),
        ("private_key.sign()",
         "Calcula hash^d mod n — a operação matemática central da assinatura digital"),
        ("public_key.verify()",
         "Calcula assinatura^e mod n e compara — a verificação criptográfica"),
        ("serialization.*",
         "Converte as chaves entre o formato binário interno e o formato texto PEM (arquivos .pem)"),
        ("padding.PKCS1v15()",
         "Define o esquema de padding RSA — como os bytes são organizados antes da operação mod n"),
        ("hashes.SHA256()",
         "Especifica que o hash usado é SHA-256 (256 bits / 32 bytes)"),
    ]
    story.append(info_table(rows, styles))

    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("Analogia:", styles["subsection"]))
    story.append(colored_box(
        "O pacote 'cryptography' é como uma calculadora científica. "
        "Ela não pertence ao experimento — ela executa os cálculos. "
        "O crypto_demo.py é o experimento (a lógica do BR-UTM); "
        "o pacote cryptography faz as operações matemáticas RSA e SHA.",
        LIGHT_BLUE, NAVY, styles))

    story.append(Spacer(1, 0.3*cm))
    story.append(Paragraph("Camadas internas do pacote:", styles["subsection"]))
    story.append(Paragraph(
        "O pacote cryptography tem duas camadas de API:\n\n"
        "hazmat  (Hazardous Materials) — operações primitivas de baixo nível,\n"
        "                               como RSA, AES, SHA. Requerem conhecimento\n"
        "                               técnico para usar com segurança.\n\n"
        "high-level API              — operações de alto nível como x509, FERNET.\n"
        "                               Mais fácil de usar corretamente.",
        styles["code"]))

    story.append(Paragraph(
        "O <b>crypto_demo.py</b> usa deliberadamente a camada <b>hazmat</b> para expor "
        "os detalhes matemáticos ao máximo, tornando a demonstração mais didática.",
        styles["note"]))

    story.append(Spacer(1, 0.4*cm))
    return story


def build_summary(styles: dict) -> list:
    story = []
    story.append(Paragraph("5. Resumo do Fluxo Completo", styles["section"]))
    story.append(Spacer(1, 0.3*cm))

    flow_data = [
        ["Etapa", "Entrada", "Processamento", "Saída"],
        ["1 — Chaves",    "Parâmetros RSA\n2048 bits",  "Geração de\nnúmeros primos",      "private_key.pem\npublic_key.pem"],
        ["2 — Hash",      "output.xml\n(51 KB)",        "SHA-256\n(efeito avalanche)",      "hash de 64 chars\nhex (256 bits)"],
        ["3 — Assinar",   "hash (32 bytes)\nchave priv","hash^d mod n\n(operação RSA)",    "assinatura\n256 bytes"],
        ["4 — Manifesto", "hash + assinatura",          "Serialização\nJSON",               "demo_manifesto\n.json"],
        ["5 — Verificar", "arquivo + manifesto\n+ pub key","s^e mod n\ncomparação hash",   "AUTÊNTICO\nou ADULTERADO"],
    ]

    col_w = (PAGE_W - 2*MARGIN) / 4
    t = Table(flow_data, colWidths=[col_w]*4)
    t.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0),  NAVY),
        ("TEXTCOLOR",    (0, 0), (-1, 0),  WHITE),
        ("FONTNAME",     (0, 0), (-1, 0),  "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS",(0, 1),(-1, -1), [LIGHT_BLUE, WHITE]),
        ("GRID",         (0, 0), (-1, -1), 0.4, colors.HexColor("#B0BEC5")),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING",   (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 5),
    ]))
    story.append(t)
    story.append(Spacer(1, 0.4*cm))

    story.append(Paragraph("Princípio fundamental:", styles["subsection"]))
    story.append(colored_box(
        "Em nenhum momento o arquivo XML é cifrado ou ocultado. "
        "O que é protegido é a sua INTEGRIDADE: qualquer alteração posterior à assinatura "
        "é detectada imediatamente pela verificação do hash. "
        "Assinatura digital ≠ Criptografia de conteúdo.",
        LIGHT_BLUE, NAVY, styles))

    story.append(Spacer(1, 0.4*cm))
    return story


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> int:
    output_dir = Path("C:/Users/Master/OneDrive/28.ICEA/PROJETO_BR-UTM/ASSINATURA_DIGITAL/br-utm-certidao/outputs/docs")
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = output_dir / "documentacao_crypto_demo.pdf"
    # Remove existing file to avoid PermissionError from locked files
    if out_path.exists():
        try:
            out_path.unlink()
        except PermissionError:
            import time
            alt = output_dir / f"documentacao_crypto_demo_{int(time.time())}.pdf"
            out_path = alt

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=1.5*cm,
        bottomMargin=1.4*cm,
        title="BR-UTM — Documentação crypto_demo.py",
        author="ICEA — Instituto de Controle do Espaço Aéreo",
        subject="Demonstração Educacional de Assinatura Digital RSA",
    )

    styles = build_styles()
    story  = []

    story += build_cover(styles)
    story += build_intro(styles)
    story.append(PageBreak())
    story += build_steps(styles)
    story.append(PageBreak())
    story += build_math(styles)
    story += build_cryptography_package(styles)
    story += build_summary(styles)

    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)

    print(f"[OK] PDF gerado: {out_path}")
    print(f"     Tamanho: {out_path.stat().st_size:,} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main())

