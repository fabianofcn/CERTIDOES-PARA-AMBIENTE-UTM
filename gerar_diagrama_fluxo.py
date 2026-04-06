#!/usr/bin/env python3
"""
gerar_diagrama_fluxo.py — Gera imagem PNG do fluxo implementado do projeto BR-UTM Lab
no mesmo estilo do diagrama-exemplo-brutmlab.drawio, com indicação visual de
status (implementado / parcial / não implementado).

Uso:
    python gerar_diagrama_fluxo.py
    python gerar_diagrama_fluxo.py --out outputs/diagrama_fluxo_br_utm.png
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# ─────────────────────────────────────────────────────────────────────────────
# Paleta de cores
# ─────────────────────────────────────────────────────────────────────────────
BG          = (245, 247, 250)
WHITE       = (255, 255, 255)

# Zonas
ZONE_LAB_BG     = (230, 240, 252)
ZONE_LAB_BORDER = (18,  59,  99)
ZONE_UTM_BG     = (230, 252, 238)
ZONE_UTM_BORDER = (15,  90,  50)

# Status de nós
DONE_FILL    = (209, 236, 214)   # verde claro
DONE_BORDER  = (12,  94,  42)
DONE_TEXT    = (10,  70,  30)

PARTIAL_FILL   = (255, 243, 205)  # amarelo claro
PARTIAL_BORDER = (180, 120,   0)
PARTIAL_TEXT   = (100,  65,   0)

MISSING_FILL   = (252, 220, 220)  # vermelho claro
MISSING_BORDER = (180,  30,  30)
MISSING_TEXT   = (140,  20,  20)

# Nós especiais (dados/artefatos — elipses)
DATA_FILL   = (220, 232, 252)
DATA_BORDER = (60,  100, 180)
DATA_TEXT   = (20,   50, 130)

# Setas
ARROW_DONE    = (12,  94,  42)
ARROW_PARTIAL = (180, 120,   0)
ARROW_MISSING = (180,  30,  30)
ARROW_DATA    = (60,  100, 180)

# Textos legenda
LEG_BG = (255, 255, 255)

# ─────────────────────────────────────────────────────────────────────────────
# Fontes
# ─────────────────────────────────────────────────────────────────────────────
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates_bold = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    candidates_reg = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    ]
    paths = candidates_bold if bold else candidates_reg
    for p in paths:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


# ─────────────────────────────────────────────────────────────────────────────
# Primitivos de desenho
# ─────────────────────────────────────────────────────────────────────────────
def draw_rect(d: ImageDraw.ImageDraw, x, y, w, h, fill, border, radius=12, lw=2):
    d.rounded_rectangle([x, y, x + w, y + h], radius=radius, fill=fill, outline=border, width=lw)


def draw_ellipse(d: ImageDraw.ImageDraw, cx, cy, rx, ry, fill, border, lw=2):
    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill, outline=border, width=lw)


def draw_cylinder(d: ImageDraw.ImageDraw, cx, cy, w, h, fill, border, lw=2):
    """Simula cilindro (BD) com retângulo + elipse topo."""
    th = max(12, h // 6)
    rx, ry = w // 2, th // 2
    # retângulo corpo
    d.rectangle([cx - rx, cy - h // 2 + ry, cx + rx, cy + h // 2], fill=fill, outline=None)
    # elipse base
    d.ellipse([cx - rx, cy + h // 2 - th, cx + rx, cy + h // 2 + th // 2],
              fill=fill, outline=border, width=lw)
    # elipse topo
    d.ellipse([cx - rx, cy - h // 2, cx + rx, cy - h // 2 + th * 2],
              fill=fill, outline=border, width=lw)
    # laterais
    d.rectangle([cx - rx, cy - h // 2 + ry, cx + rx + 1, cy + h // 2],
                fill=fill, outline=None)
    d.line([cx - rx, cy - h // 2 + ry, cx - rx, cy + h // 2], fill=border, width=lw)
    d.line([cx + rx, cy - h // 2 + ry, cx + rx, cy + h // 2], fill=border, width=lw)
    d.line([cx - rx, cy + h // 2, cx + rx, cy + h // 2], fill=border, width=lw)


def multiline_centered(d: ImageDraw.ImageDraw, cx, cy, text, font, color, line_h=None):
    lines = text.split("\n")
    if line_h is None:
        try:
            bbox = font.getbbox("Ag")
            line_h = bbox[3] - bbox[1] + 3
        except Exception:
            line_h = 14
    total_h = line_h * len(lines)
    y0 = cy - total_h // 2
    for i, line in enumerate(lines):
        try:
            bbox = font.getbbox(line)
            tw = bbox[2] - bbox[0]
        except Exception:
            tw = len(line) * 7
        d.text((cx - tw // 2, y0 + i * line_h), line, fill=color, font=font)


def draw_arrow(d: ImageDraw.ImageDraw, x1, y1, x2, y2, color, lw=2, dashed=False):
    """Desenha seta com ponta de triângulo."""
    if dashed:
        segs = 10
        dx = (x2 - x1) / segs
        dy = (y2 - y1) / segs
        for i in range(0, segs, 2):
            d.line([(x1 + dx * i, y1 + dy * i), (x1 + dx * (i + 1), y1 + dy * (i + 1))],
                   fill=color, width=lw)
    else:
        d.line([(x1, y1), (x2, y2)], fill=color, width=lw)

    # ponta
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 10
    a1 = angle + math.radians(145)
    a2 = angle - math.radians(145)
    p1 = (x2 + size * math.cos(a1), y2 + size * math.sin(a1))
    p2 = (x2 + size * math.cos(a2), y2 + size * math.sin(a2))
    d.polygon([(x2, y2), p1, p2], fill=color)


def draw_polyline_arrow(d: ImageDraw.ImageDraw, points, color, lw=2, dashed=False):
    """Desenha seta com múltiplos segmentos (cotovelo)."""
    for i in range(len(points) - 1):
        x1, y1 = points[i]
        x2, y2 = points[i + 1]
        if dashed:
            segs = max(4, int(math.hypot(x2 - x1, y2 - y1) // 8))
            dx = (x2 - x1) / segs
            dy = (y2 - y1) / segs
            for j in range(0, segs, 2):
                d.line([(x1 + dx * j, y1 + dy * j), (x1 + dx * (j + 1), y1 + dy * (j + 1))],
                       fill=color, width=lw)
        else:
            d.line([(x1, y1), (x2, y2)], fill=color, width=lw)
    # ponta
    x1, y1 = points[-2]
    x2, y2 = points[-1]
    angle = math.atan2(y2 - y1, x2 - x1)
    size = 10
    a1 = angle + math.radians(145)
    a2 = angle - math.radians(145)
    p1 = (x2 + size * math.cos(a1), y2 + size * math.sin(a1))
    p2 = (x2 + size * math.cos(a2), y2 + size * math.sin(a2))
    d.polygon([(x2, y2), p1, p2], fill=color)


# ─────────────────────────────────────────────────────────────────────────────
# Nós do diagrama (cx, cy, w, h, shape, label, status, sublabel)
# shape: "rect" | "ellipse" | "cylinder" | "diamond"
# status: "done" | "partial" | "missing" | "data" | "zone_lab" | "zone_utm"
# ─────────────────────────────────────────────────────────────────────────────

def status_colors(status):
    return {
        "done":    (DONE_FILL,    DONE_BORDER,    DONE_TEXT),
        "partial": (PARTIAL_FILL, PARTIAL_BORDER, PARTIAL_TEXT),
        "missing": (MISSING_FILL, MISSING_BORDER, MISSING_TEXT),
        "data":    (DATA_FILL,    DATA_BORDER,    DATA_TEXT),
    }.get(status, (WHITE, (100, 100, 100), (30, 30, 30)))


# ─────────────────────────────────────────────────────────────────────────────
# Construção do diagrama
# ─────────────────────────────────────────────────────────────────────────────

W, H = 1700, 2600
MARGIN = 40


def build_diagram(out_path: Path):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)

    fB  = _font(28, bold=True)
    fM  = _font(22, bold=False)
    fS  = _font(18, bold=False)
    fSB = _font(18, bold=True)
    fXS = _font(15, bold=False)
    fT  = _font(48, bold=True)
    fZone = _font(36, bold=True)

    # ── Título ────────────────────────────────────────────────────────────────
    title = "BR-UTM Lab — Diagrama de Fluxo do Projeto"
    try:
        tw = fT.getbbox(title)[2]
    except Exception:
        tw = len(title) * 22
    d.text(((W - tw) // 2, 18), title, fill=ZONE_LAB_BORDER, font=fT)

    # ── Legenda ───────────────────────────────────────────────────────────────
    lx, ly = W - 330, 80
    d.rounded_rectangle([lx - 10, ly - 10, lx + 310, ly + 220], radius=10,
                        fill=WHITE, outline=(180, 180, 180), width=2)
    d.text((lx + 5, ly), "LEGENDA", fill=(50, 50, 50), font=fSB)
    items = [
        (DONE_FILL,    DONE_BORDER,    "✅  Implementado"),
        (PARTIAL_FILL, PARTIAL_BORDER, "⚠   Parcial / Condicional"),
        (MISSING_FILL, MISSING_BORDER, "❌  Não implementado"),
        (DATA_FILL,    DATA_BORDER,    "◉   Dados / Artefatos"),
    ]
    for i, (fill, border, label) in enumerate(items):
        bx, by = lx + 5, ly + 32 + i * 44
        d.rounded_rectangle([bx, by, bx + 28, by + 28], radius=5,
                            fill=fill, outline=border, width=2)
        d.text((bx + 36, by + 4), label, fill=(40, 40, 40), font=fS)

    # ══════════════════════════════════════════════════════════════════════════
    # ZONA BR-UTM LAB
    # ══════════════════════════════════════════════════════════════════════════
    lab_x, lab_y, lab_w, lab_h = MARGIN, 90, W - 2 * MARGIN - 300, 1320
    d.rounded_rectangle([lab_x, lab_y, lab_x + lab_w, lab_y + lab_h],
                        radius=18, fill=ZONE_LAB_BG, outline=ZONE_LAB_BORDER, width=3)
    d.text((lab_x + 18, lab_y + 10), "BR-UTM Lab", fill=ZONE_LAB_BORDER, font=fZone)

    # ── Linha 1: Inputs ───────────────────────────────────────────────────────
    # Input usuário (elipse)
    n_input = (220, 260, 190, 110)   # cx, cy, rx, ry
    draw_ellipse(d, *n_input, DATA_FILL, DATA_BORDER)
    multiline_centered(d, n_input[0], n_input[1],
                       "Inputs Usuário\nURL + Dados\nda Empresa", fXS, DATA_TEXT)

    # Token (parcial — elipse menor acima)
    n_token = (220, 145, 130, 45)
    draw_ellipse(d, *n_token, PARTIAL_FILL, PARTIAL_BORDER)
    multiline_centered(d, n_token[0], n_token[1],
                       "⚠ Token Auth\n(parcial)", fXS, PARTIAL_TEXT)

    # seta token → input
    draw_arrow(d, 220, 190, 220, 245, ARROW_PARTIAL)
    d.text((228, 205), "token não\nvalidado", fill=PARTIAL_TEXT, font=_font(13))

    # ── BR-UTM Lab (motor central) ────────────────────────────────────────────
    n_motor = (560, 260, 160, 70)  # cx, cy, w, h
    draw_rect(d, n_motor[0] - n_motor[2]//2, n_motor[1] - n_motor[3]//2,
              n_motor[2], n_motor[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_motor[0], n_motor[1],
                       "BR-UTM Lab\n(create_dual_issue)", fSB, DONE_TEXT)

    # seta input → motor
    draw_arrow(d, n_input[0] + n_input[2], n_input[1],
               n_motor[0] - n_motor[2]//2, n_motor[1], ARROW_DONE)

    # ── output.xml (elipse) ───────────────────────────────────────────────────
    n_xml = (870, 260, 90, 45)
    draw_ellipse(d, *n_xml, DATA_FILL, DATA_BORDER)
    multiline_centered(d, n_xml[0], n_xml[1], "output.xml\n(Robot FW)", fXS, DATA_TEXT)

    # seta motor → output.xml
    draw_arrow(d, n_motor[0] + n_motor[2]//2, n_motor[1],
               n_xml[0] - n_xml[2], n_xml[1], ARROW_DONE)

    # ── parse_robot_xml ───────────────────────────────────────────────────────
    n_parse = (560, 410, 160, 60)
    draw_rect(d, n_parse[0] - n_parse[2]//2, n_parse[1] - n_parse[3]//2,
              n_parse[2], n_parse[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_parse[0], n_parse[1],
                       "parse_robot_xml()\nLê testes + SHA-256", fXS, DONE_TEXT)
    draw_arrow(d, n_motor[0], n_motor[1] + n_motor[3]//2,
               n_parse[0], n_parse[1] - n_parse[3]//2, ARROW_DONE)
    draw_arrow(d, n_xml[0], n_xml[1] + n_xml[3],
               n_parse[0] + 80, n_parse[1] - n_parse[3]//2, ARROW_DONE)

    # ── parsed dict (elipse) ──────────────────────────────────────────────────
    n_parsed = (560, 530, 130, 50)
    draw_ellipse(d, *n_parsed, DATA_FILL, DATA_BORDER)
    multiline_centered(d, n_parsed[0], n_parsed[1],
                       "parsed (dict)\ntests | summary", fXS, DATA_TEXT)
    draw_arrow(d, n_parse[0], n_parse[1] + n_parse[3]//2,
               n_parsed[0], n_parsed[1] - n_parsed[3], ARROW_DONE)

    # ── Adicionar Metadados Empresa ───────────────────────────────────────────
    n_meta = (320, 530, 160, 60)
    draw_rect(d, n_meta[0] - n_meta[2]//2, n_meta[1] - n_meta[3]//2,
              n_meta[2], n_meta[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_meta[0], n_meta[1],
                       "Adicionar Metadados\nEmpresa (USS)", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_parsed[0] - n_parsed[2], n_parsed[1]),
                            (n_meta[0] + n_meta[2]//2, n_meta[1])], ARROW_DONE)

    # ── output2.xml (parcial) ─────────────────────────────────────────────────
    n_xml2 = (320, 670, 90, 45)
    draw_ellipse(d, *n_xml2, PARTIAL_FILL, PARTIAL_BORDER)
    multiline_centered(d, n_xml2[0], n_xml2[1],
                       "⚠ output2.xml\n(parcial)", fXS, PARTIAL_TEXT)
    draw_arrow(d, n_meta[0], n_meta[1] + n_meta[3]//2,
               n_xml2[0], n_xml2[1] - n_xml2[3], ARROW_PARTIAL)
    d.text((330, 620), "metadados no\ndocumento, não XML", fill=PARTIAL_TEXT, font=_font(13))

    # ── BD Relatórios (não implementado — cilindro) ───────────────────────────
    n_bd_cx, n_bd_cy = 870, 400
    draw_cylinder(d, n_bd_cx, n_bd_cy, 110, 90, MISSING_FILL, MISSING_BORDER)
    multiline_centered(d, n_bd_cx, n_bd_cy,
                       "❌ BD Relatórios\n(SQLite — falta)", fXS, MISSING_TEXT)
    draw_polyline_arrow(d, [(n_xml[0], n_xml[1] + n_xml[3]),
                            (n_xml[0], n_bd_cy),
                            (n_bd_cx - 55, n_bd_cy)], ARROW_MISSING, dashed=True)

    # ── make_cert_number + make_public_code ───────────────────────────────────
    n_certnum = (420, 670, 140, 55)
    draw_rect(d, n_certnum[0] - n_certnum[2]//2, n_certnum[1] - n_certnum[3]//2,
              n_certnum[2], n_certnum[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_certnum[0], n_certnum[1],
                       "make_cert_number()\nBR-UTM-CERT-...", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_parsed[0], n_parsed[1] + n_parsed[3]),
                            (n_parsed[0], 690),
                            (n_certnum[0] + n_certnum[2]//2, 670)], ARROW_DONE)

    n_pubcode = (660, 670, 155, 55)
    draw_rect(d, n_pubcode[0] - n_pubcode[2]//2, n_pubcode[1] - n_pubcode[3]//2,
              n_pubcode[2], n_pubcode[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_pubcode[0], n_pubcode[1],
                       "make_public_code()\nBRU-XXXXXX-...", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_parsed[0], n_parsed[1] + n_parsed[3]),
                            (n_parsed[0], 690),
                            (n_pubcode[0] - n_pubcode[2]//2, 670)], ARROW_DONE)

    # ── SHA-256 (Cálculo do Hash) ─────────────────────────────────────────────
    n_hash_proc = (540, 800, 150, 55)
    draw_rect(d, n_hash_proc[0] - n_hash_proc[2]//2, n_hash_proc[1] - n_hash_proc[3]//2,
              n_hash_proc[2], n_hash_proc[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_hash_proc[0], n_hash_proc[1],
                       "Cálculo do Hash\nsha256_file()", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_certnum[0], n_certnum[1] + n_certnum[3]//2),
                            (n_certnum[0], 820), (n_hash_proc[0] - 50, 800)], ARROW_DONE)
    draw_polyline_arrow(d, [(n_pubcode[0], n_pubcode[1] + n_pubcode[3]//2),
                            (n_pubcode[0], 820), (n_hash_proc[0] + 60, 800)], ARROW_DONE)

    n_hash = (540, 900, 85, 40)
    draw_ellipse(d, *n_hash, DATA_FILL, DATA_BORDER)
    multiline_centered(d, n_hash[0], n_hash[1], "Hash\n(SHA-256)", fXS, DATA_TEXT)
    draw_arrow(d, n_hash_proc[0], n_hash_proc[1] + n_hash_proc[3]//2,
               n_hash[0], n_hash[1] - n_hash[3], ARROW_DONE)

    # ── build_verification_url + QR ───────────────────────────────────────────
    n_verurl = (350, 800, 155, 55)
    draw_rect(d, n_verurl[0] - n_verurl[2]//2, n_verurl[1] - n_verurl[3]//2,
              n_verurl[2], n_verurl[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_verurl[0], n_verurl[1],
                       "build_verification_url()\n+ QR Code (qrcode)", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_certnum[0], n_certnum[1] + n_certnum[3]//2),
                            (n_certnum[0], 820), (n_verurl[0] + 60, 800)], ARROW_DONE)

    # ── Gerar Chave (key.pem / cert.pem) ─────────────────────────────────────
    n_genkey = (800, 800, 155, 55)
    draw_rect(d, n_genkey[0] - n_genkey[2]//2, n_genkey[1] - n_genkey[3]//2,
              n_genkey[2], n_genkey[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_genkey[0], n_genkey[1],
                       "Gerar Chave\ngenerate_self_signed_cert()", fXS, DONE_TEXT)

    n_keypem = (720, 930, 80, 40)
    draw_ellipse(d, *n_keypem, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_keypem[0], n_keypem[1], "key.pem\n(privada)", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_genkey[0] - 20, n_genkey[1] + n_genkey[3]//2),
                            (n_keypem[0], n_keypem[1] - n_keypem[3])], ARROW_DONE)

    n_certpem = (870, 930, 80, 40)
    draw_ellipse(d, *n_certpem, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_certpem[0], n_certpem[1], "cert.pem\n(pública)", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_genkey[0] + 20, n_genkey[1] + n_genkey[3]//2),
                            (n_certpem[0], n_certpem[1] - n_certpem[3])], ARROW_DONE)

    # ── Build Documents (certidão + relatório) ────────────────────────────────
    n_certdoc = (250, 1000, 160, 60)
    draw_rect(d, n_certdoc[0] - n_certdoc[2]//2, n_certdoc[1] - n_certdoc[3]//2,
              n_certdoc[2], n_certdoc[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_certdoc[0], n_certdoc[1],
                       "build_certificate_doc()\nCertidão Oficial", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_hash[0] - n_hash[2], n_hash[1]),
                            (n_certdoc[0] + n_certdoc[2]//2, n_certdoc[1])], ARROW_DONE)

    n_repdoc = (480, 1000, 160, 60)
    draw_rect(d, n_repdoc[0] - n_repdoc[2]//2, n_repdoc[1] - n_repdoc[3]//2,
              n_repdoc[2], n_repdoc[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_repdoc[0], n_repdoc[1],
                       "build_technical_report_doc()\nRelatório Técnico", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_hash[0], n_hash[1] + n_hash[3]),
                            (n_hash[0], 1020), (n_repdoc[0] + 20, 1000)], ARROW_DONE)

    # ── convert_docx_to_pdf ───────────────────────────────────────────────────
    n_topdf = (365, 1120, 200, 55)
    draw_rect(d, n_topdf[0] - n_topdf[2]//2, n_topdf[1] - n_topdf[3]//2,
              n_topdf[2], n_topdf[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_topdf[0], n_topdf[1],
                       "convert_docx_to_pdf()\nLibreOffice headless", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_certdoc[0], n_certdoc[1] + n_certdoc[3]//2),
                            (n_certdoc[0], 1140), (n_topdf[0] - 60, 1120)], ARROW_DONE)
    draw_polyline_arrow(d, [(n_repdoc[0], n_repdoc[1] + n_repdoc[3]//2),
                            (n_repdoc[0], 1140), (n_topdf[0] + 60, 1120)], ARROW_DONE)

    # ── Criptografar / Assinar PAdES ──────────────────────────────────────────
    n_sign = (660, 1040, 165, 60)
    draw_rect(d, n_sign[0] - n_sign[2]//2, n_sign[1] - n_sign[3]//2,
              n_sign[2], n_sign[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_sign[0], n_sign[1],
                       "Criptografar / sign_pdf()\nPAdES — pyhanko", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_keypem[0], n_keypem[1] + n_keypem[3]),
                            (n_keypem[0], 1060), (n_sign[0] - 50, 1040)], ARROW_DONE)
    draw_polyline_arrow(d, [(n_topdf[0] + n_topdf[2]//2, n_topdf[1]),
                            (n_sign[0] - n_sign[2]//2, n_sign[1])], ARROW_DONE)

    # ── TSA ITI ───────────────────────────────────────────────────────────────
    n_tsa = (860, 1040, 150, 60)
    draw_rect(d, n_tsa[0] - n_tsa[2]//2, n_tsa[1] - n_tsa[3]//2,
              n_tsa[2], n_tsa[3], PARTIAL_FILL, PARTIAL_BORDER)
    multiline_centered(d, n_tsa[0], n_tsa[1],
                       "⚠ TSA ITI\nCarimbo de Tempo\n(requer internet)", fXS, PARTIAL_TEXT)
    draw_polyline_arrow(d, [(n_certpem[0], n_certpem[1] + n_certpem[3]),
                            (n_certpem[0], 1060), (n_tsa[0] - 10, 1040)], ARROW_PARTIAL)
    draw_arrow(d, n_sign[0] + n_sign[2]//2, n_sign[1],
               n_tsa[0] - n_tsa[2]//2, n_tsa[1], ARROW_PARTIAL, dashed=True)

    # ── Assinatura (artefato) ─────────────────────────────────────────────────
    n_sig_art = (660, 1175, 100, 50)
    draw_ellipse(d, *n_sig_art, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_sig_art[0], n_sig_art[1],
                       "Assinatura\n(PAdES)", fXS, DONE_TEXT)
    draw_arrow(d, n_sign[0], n_sign[1] + n_sign[3]//2,
               n_sig_art[0], n_sig_art[1] - n_sig_art[3], ARROW_DONE)

    # ── sign_manifesto ────────────────────────────────────────────────────────
    n_signman = (365, 1240, 175, 60)
    draw_rect(d, n_signman[0] - n_signman[2]//2, n_signman[1] - n_signman[3]//2,
              n_signman[2], n_signman[3], DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_signman[0], n_signman[1],
                       "_sign_manifesto()\nRSA-PKCS1v15-SHA256", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_topdf[0], n_topdf[1] + n_topdf[3]//2),
                            (n_topdf[0], 1260), (n_signman[0] + 50, 1240)], ARROW_DONE)

    # ── Outputs finais ────────────────────────────────────────────────────────
    n_cpdf = (200, 1360, 130, 55)
    draw_ellipse(d, *n_cpdf, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_cpdf[0], n_cpdf[1],
                       "cert_ASSINADA.pdf\n✅ Certidão", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_sig_art[0] - n_sig_art[2], n_sig_art[1]),
                            (n_cpdf[0] + n_cpdf[2], n_cpdf[1])], ARROW_DONE)

    n_rpdf = (400, 1360, 130, 55)
    draw_ellipse(d, *n_rpdf, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_rpdf[0], n_rpdf[1],
                       "relatorio_ASSINADO.pdf\n✅ Relatório", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_signman[0], n_signman[1] + n_signman[3]//2),
                            (n_signman[0], 1370), (n_rpdf[0] + n_rpdf[2], 1370)], ARROW_DONE)

    n_json = (620, 1360, 130, 55)
    draw_ellipse(d, *n_json, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_json[0], n_json[1],
                       "manifesto.json\n✅ + RSA sign", fXS, DONE_TEXT)
    draw_polyline_arrow(d, [(n_signman[0], n_signman[1] + n_signman[3]//2),
                            (n_signman[0], 1380), (n_json[0] - n_json[2], 1380),
                            (n_json[0] - n_json[2], n_json[1])], ARROW_DONE)

    # ══════════════════════════════════════════════════════════════════════════
    # ZONA UTM
    # ══════════════════════════════════════════════════════════════════════════
    utm_x, utm_y, utm_w, utm_h = MARGIN, 1450, W - 2 * MARGIN - 300, 1080
    d.rounded_rectangle([utm_x, utm_y, utm_x + utm_w, utm_y + utm_h],
                        radius=18, fill=ZONE_UTM_BG, outline=ZONE_UTM_BORDER, width=3)
    d.text((utm_x + 18, utm_y + 10), "Zona UTM", fill=ZONE_UTM_BORDER, font=fZone)

    # ── Seta zona Lab → Zona UTM ──────────────────────────────────────────────
    draw_polyline_arrow(d, [(n_cpdf[0], n_cpdf[1] + n_cpdf[3]),
                            (n_cpdf[0], 1510),
                            (220, 1510)], ARROW_DONE)
    d.text((60, 1465), "Assinatura\n+ Dados", fill=DONE_TEXT, font=fXS)

    # ── Inputs Zona UTM ───────────────────────────────────────────────────────
    n_utm_sig = (220, 1580, 110, 55)
    draw_ellipse(d, *n_utm_sig, DONE_FILL, DONE_BORDER)
    multiline_centered(d, n_utm_sig[0], n_utm_sig[1],
                       "Assinatura\n(PDF PAdES)", fXS, DONE_TEXT)

    n_utm_data = (430, 1540, 130, 65)
    draw_ellipse(d, *n_utm_data, DATA_FILL, DATA_BORDER)
    multiline_centered(d, n_utm_data[0], n_utm_data[1],
                       "Versão Software\n+ Nome Empresa\n+ Data Validação", fXS, DATA_TEXT)

    # ── Checar Informações ────────────────────────────────────────────────────
    n_check = (630, 1640, 165, 65)
    draw_rect(d, n_check[0] - n_check[2]//2, n_check[1] - n_check[3]//2,
              n_check[2], n_check[3], MISSING_FILL, MISSING_BORDER)
    multiline_centered(d, n_check[0], n_check[1],
                       "❌ Checar Informações\n(endpoint /verificar)\nfalta implementar", fXS, MISSING_TEXT)
    draw_polyline_arrow(d, [(n_utm_sig[0] + n_utm_sig[2], n_utm_sig[1]),
                            (n_check[0] - n_check[2]//2, n_check[1])], ARROW_MISSING, dashed=True)
    draw_polyline_arrow(d, [(n_utm_data[0] + n_utm_data[2], n_utm_data[1]),
                            (n_check[0] - n_check[2]//2, n_check[1])], ARROW_MISSING, dashed=True)

    # seta BD → Checar (dependência)
    draw_polyline_arrow(d, [(n_bd_cx - 55, n_bd_cy),
                            (50, n_bd_cy),
                            (50, 1640),
                            (n_check[0] - n_check[2]//2, 1640)], ARROW_MISSING, dashed=True)
    d.text((55, 1300), "depende\nde BD", fill=MISSING_TEXT, font=_font(13))

    # ── Decisão: Válido / Inválido ────────────────────────────────────────────
    # Diamante
    def draw_diamond(cx, cy, w, h, fill, border, lw=2):
        pts = [(cx, cy - h//2), (cx + w//2, cy), (cx, cy + h//2), (cx - w//2, cy)]
        d.polygon(pts, fill=fill, outline=None)
        d.line(pts + [pts[0]], fill=border, width=lw)

    n_dec = (630, 1790, 130, 70)
    draw_diamond(n_dec[0], n_dec[1], n_dec[2], n_dec[3], MISSING_FILL, MISSING_BORDER)
    multiline_centered(d, n_dec[0], n_dec[1], "Válido?", fSB, MISSING_TEXT)
    draw_arrow(d, n_check[0], n_check[1] + n_check[3]//2,
               n_dec[0], n_dec[1] - n_dec[3]//2, ARROW_MISSING, dashed=True)

    # ── Válido → Selecionar Área DASA ────────────────────────────────────────
    n_dasa = (870, 1770, 175, 65)
    draw_rect(d, n_dasa[0] - n_dasa[2]//2, n_dasa[1] - n_dasa[3]//2,
              n_dasa[2], n_dasa[3], MISSING_FILL, MISSING_BORDER)
    multiline_centered(d, n_dasa[0], n_dasa[1],
                       "❌ Selecionar Área DASA\ndepende: API + Token\n+ Mapeamento escopo", fXS, MISSING_TEXT)
    draw_polyline_arrow(d, [(n_dec[0] + n_dec[2]//2, n_dec[1]),
                            (n_dasa[0] - n_dasa[2]//2, n_dasa[1])], ARROW_MISSING, dashed=True)
    d.text((730, 1750), "Válido", fill=DONE_TEXT, font=fXS)

    # ── Inválido → Software Inválido ──────────────────────────────────────────
    n_invalid = (430, 1920, 120, 60)
    draw_ellipse(d, *n_invalid, PARTIAL_FILL, PARTIAL_BORDER)
    multiline_centered(d, n_invalid[0], n_invalid[1],
                       "⚠ Software\nInválido\n(parcial)", fXS, PARTIAL_TEXT)
    draw_polyline_arrow(d, [(n_dec[0], n_dec[1] + n_dec[3]//2),
                            (n_dec[0], 1940), (n_invalid[0] + n_invalid[2], 1940),
                            (n_invalid[0] + n_invalid[2], n_invalid[1])], ARROW_PARTIAL, dashed=True)
    d.text((470, 1870), "Inválido", fill=PARTIAL_TEXT, font=fXS)

    # ── Portal BR-UTM (parcial) ───────────────────────────────────────────────
    n_portal = (220, 1790, 165, 65)
    draw_rect(d, n_portal[0] - n_portal[2]//2, n_portal[1] - n_portal[3]//2,
              n_portal[2], n_portal[3], PARTIAL_FILL, PARTIAL_BORDER)
    multiline_centered(d, n_portal[0], n_portal[1],
                       "⚠ Registro Portal\nBR-UTM\n(falta URL real)", fXS, PARTIAL_TEXT)
    draw_polyline_arrow(d, [(n_utm_sig[0], n_utm_sig[1] + n_utm_sig[3]),
                            (n_utm_sig[0], 1800), (n_portal[0] - 30, 1790)], ARROW_PARTIAL)

    # ══════════════════════════════════════════════════════════════════════════
    # TABELA DE PERCENTUAIS (rodapé)
    # ══════════════════════════════════════════════════════════════════════════
    tx, ty = MARGIN, utm_y + utm_h + 20
    d.rounded_rectangle([tx, ty, tx + utm_w, ty + 130],
                        radius=12, fill=WHITE, outline=(180, 180, 180), width=2)

    d.text((tx + 20, ty + 10), "RESUMO DE IMPLEMENTAÇÃO", fill=(30, 30, 30), font=fSB)

    stats = [
        ("✅ Implementado",              "9 features",  "50%",  DONE_FILL,    DONE_TEXT),
        ("⚠  Parcial / Condicional",    "5 features",  "27.8%", PARTIAL_FILL, PARTIAL_TEXT),
        ("❌ Não implementado",          "4 features",  "22.2%", MISSING_FILL, MISSING_TEXT),
        ("TOTAL mapeado no diagrama",   "18 features", "100%",  (240,240,240), (50,50,50)),
    ]
    col_w = utm_w // 4
    for i, (label, qty, pct, fill, txt) in enumerate(stats):
        sx = tx + i * col_w + 10
        d.rounded_rectangle([sx, ty + 40, sx + col_w - 20, ty + 120],
                            radius=8, fill=fill, outline=(180, 180, 180), width=1)
        multiline_centered(d, sx + (col_w - 20)//2, ty + 70,
                           f"{label}\n{qty}  —  {pct}", fXS, txt)

    # ══════════════════════════════════════════════════════════════════════════
    # Salvar
    # ══════════════════════════════════════════════════════════════════════════
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(str(out_path), dpi=(150, 150))
    print(f"[ OK ] Diagrama salvo em: {out_path.resolve()}")


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera diagrama de fluxo BR-UTM Lab como imagem PNG")
    ap.add_argument("--out", default="outputs/diagrama_fluxo_br_utm.png")
    args = ap.parse_args()
    build_diagram(Path(args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
