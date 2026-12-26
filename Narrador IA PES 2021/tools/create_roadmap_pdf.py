from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase import pdfmetrics
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageBreak, PageTemplate, Paragraph, Spacer,
    KeepTogether, Table, TableStyle,
)


ROOT = Path(r"C:\Users\ALIENWARE\Documents\Jogos\Liga Dus Cria\Narrador IA PES 2021")
SOURCE = Path(r"C:\Users\ALIENWARE\.codex\attachments\4259f138-4725-48c5-a43e-2edf643d7075\pasted-text.txt")
OUTPUT = ROOT / "output" / "pdf" / "Plano-de-Implementacao-Narrador-IA-PES-2021.pdf"

NAVY = colors.HexColor("#11263D")
BLUE = colors.HexColor("#1976D2")
CYAN = colors.HexColor("#17A9C6")
GOLD = colors.HexColor("#F4B942")
INK = colors.HexColor("#243343")
MUTED = colors.HexColor("#647484")
PALE = colors.HexColor("#EDF5FA")
LINE = colors.HexColor("#D7E2EA")


def register_fonts():
    fonts = Path(r"C:\Windows\Fonts")
    pdfmetrics.registerFont(TTFont("Roadmap", str(fonts / "segoeui.ttf")))
    pdfmetrics.registerFont(TTFont("Roadmap-Bold", str(fonts / "segoeuib.ttf")))
    pdfmetrics.registerFont(TTFont("Roadmap-Mono", str(fonts / "consola.ttf")))


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline(text: str) -> str:
    text = esc(text)
    text = re.sub(r"`([^`]+)`", r'<font name="Roadmap-Mono">\1</font>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r'<b>\1</b>', text)
    return text


def page_decor(canvas, doc):
    if doc.page == 1:
        return
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, height - 16 * mm, width, 16 * mm, fill=1, stroke=0)
    canvas.setFillColor(colors.white)
    canvas.setFont("Roadmap-Bold", 8.5)
    canvas.drawString(18 * mm, height - 10.2 * mm, "NARRADOR IA PARA PES 2021")
    canvas.setFillColor(CYAN)
    canvas.circle(width - 21 * mm, height - 8 * mm, 2.2 * mm, fill=1, stroke=0)
    canvas.setStrokeColor(LINE)
    canvas.line(18 * mm, 15 * mm, width - 18 * mm, 15 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Roadmap", 8)
    canvas.drawString(18 * mm, 9.5 * mm, "Plano detalhado de implementação - 16 etapas")
    canvas.drawRightString(width - 18 * mm, 9.5 * mm, f"Página {doc.page}")
    canvas.restoreState()


def build_styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontName="Roadmap-Bold", fontSize=27,
                                leading=32, textColor=colors.white, alignment=TA_LEFT, spaceAfter=8),
        "subtitle": ParagraphStyle("subtitle", fontName="Roadmap", fontSize=12.5, leading=18,
                                   textColor=colors.HexColor("#DCEAF4")),
        "h1": ParagraphStyle("h1", fontName="Roadmap-Bold", fontSize=20, leading=24,
                             textColor=NAVY, spaceBefore=8, spaceAfter=9),
        "h2": ParagraphStyle("h2", fontName="Roadmap-Bold", fontSize=15, leading=19,
                             textColor=BLUE, spaceBefore=12, spaceAfter=7, keepWithNext=True),
        "h3": ParagraphStyle("h3", fontName="Roadmap-Bold", fontSize=11.2, leading=15,
                             textColor=NAVY, spaceBefore=8, spaceAfter=4, keepWithNext=True),
        "body": ParagraphStyle("body", fontName="Roadmap", fontSize=9.5, leading=14.2,
                               textColor=INK, spaceAfter=6),
        "bullet": ParagraphStyle("bullet", fontName="Roadmap", fontSize=9.3, leading=13.5,
                                 textColor=INK, leftIndent=12, firstLineIndent=-7, bulletIndent=4, spaceAfter=2.8),
        "number": ParagraphStyle("number", fontName="Roadmap", fontSize=9.3, leading=13.5,
                                 textColor=INK, leftIndent=16, firstLineIndent=-12, spaceAfter=3),
        "result": ParagraphStyle("result", fontName="Roadmap", fontSize=9.3, leading=13.5,
                                 textColor=NAVY, leftIndent=9, rightIndent=7, borderColor=CYAN,
                                 borderWidth=0, borderPadding=7, backColor=PALE, spaceBefore=5, spaceAfter=8),
        "quote": ParagraphStyle("quote", fontName="Roadmap", fontSize=9.5, leading=14,
                                textColor=NAVY, leftIndent=14, rightIndent=8, borderColor=GOLD,
                                borderWidth=1.5, borderPadding=7, spaceBefore=4, spaceAfter=7),
        "code": ParagraphStyle("code", fontName="Roadmap-Mono", fontSize=8.2, leading=11.5,
                               textColor=colors.HexColor("#E7EEF5"), backColor=NAVY,
                               borderPadding=8, leftIndent=5, rightIndent=5, spaceBefore=4, spaceAfter=8),
        "toc": ParagraphStyle("toc", fontName="Roadmap", fontSize=9.4, leading=13.5, textColor=INK),
    }


def cover(story, styles):
    banner = Table([[Paragraph("PLANO DE IMPLEMENTAÇÃO", ParagraphStyle(
        "kicker", fontName="Roadmap-Bold", fontSize=10, textColor=GOLD, leading=13))]],
        colWidths=[174 * mm], rowHeights=[10 * mm])
    banner.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 8 * mm)]))
    story += [Spacer(1, 31 * mm), banner]
    hero = Table([[
        Paragraph("Narrador por IA<br/>para PES 2021", styles["title"]),
        Paragraph("16", ParagraphStyle("big", fontName="Roadmap-Bold", fontSize=52, leading=55,
                                       textColor=colors.white, alignment=TA_CENTER)),
    ]], colWidths=[125 * mm, 49 * mm], rowHeights=[65 * mm])
    hero.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (0, 0), 9 * mm), ("RIGHTPADDING", (1, 0), (1, 0), 6 * mm),
        ("LINEBEFORE", (1, 0), (1, 0), 1, colors.HexColor("#38516B")),
    ]))
    story += [hero, Spacer(1, 6 * mm)]
    story.append(Paragraph(
        "Roteiro completo para captura de eventos, geração de frases, voz em tempo real, "
        "integração ao launcher Liga Dus Cria e distribuição.",
        ParagraphStyle("coverbody", fontName="Roadmap", fontSize=13, leading=19, textColor=NAVY)))
    story += [Spacer(1, 13 * mm)]
    meta = Table([
        ["PROJETO", "Narração esportiva automática com baixa latência"],
        ["PLATAFORMA", "eFootball PES 2021 + Sider + Liga Dus Cria"],
        ["MÉTODO", "Validação incremental em 16 etapas"],
    ], colWidths=[35 * mm, 139 * mm])
    meta.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (0, -1), "Roadmap-Bold"), ("FONTNAME", (1, 0), (1, -1), "Roadmap"),
        ("FONTSIZE", (0, 0), (-1, -1), 9), ("TEXTCOLOR", (0, 0), (0, -1), BLUE),
        ("TEXTCOLOR", (1, 0), (1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), .5, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story += [meta, PageBreak()]


def overview(story, styles):
    story.append(Paragraph("Visão geral das 16 etapas", styles["h1"]))
    names = [
        "Definir a primeira versão", "Escolher a voz", "Preparar o ambiente",
        "Criar o monitor do PES 2021", "Localizar dados básicos na memória",
        "Localizar jogadores e posse", "Criar banco de identificação",
        "Criar detector de eventos", "Eliminar eventos falsos", "Criar gerador de frases",
        "Criar contexto da partida", "Integrar inteligência artificial",
        "Integrar texto em voz", "Trabalhar emoção e áudio pré-carregado",
        "Integrar ao launcher", "Testar e finalizar",
    ]
    rows = []
    for i in range(0, 16, 2):
        rows.append([
            Paragraph(f'<b><font color="#1976D2">{i+1:02d}</font></b>  {names[i]}', styles["toc"]),
            Paragraph(f'<b><font color="#1976D2">{i+2:02d}</font></b>  {names[i+1]}', styles["toc"]),
        ])
    table = Table(rows, colWidths=[87 * mm, 87 * mm])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.white), ("BOX", (0, 0), (-1, -1), .7, LINE),
        ("INNERGRID", (0, 0), (-1, -1), .5, LINE), ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    story += [table, Spacer(1, 7 * mm), Paragraph(
        "Princípio de execução: validar cada etapa antes de iniciar a próxima, com atenção especial "
        "à captura confiável dos acontecimentos do PES.", styles["result"]), PageBreak()]


def markdown_to_story(text, styles):
    story = []
    in_code = False
    code = []
    seen_main_title = False
    seen_general_section = False
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            if in_code:
                story.append(Paragraph("<br/>".join(esc(x).replace(" ", "&nbsp;") for x in code), styles["code"]))
                code = []
            in_code = not in_code
            continue
        if in_code:
            code.append(line)
            continue
        if not line:
            story.append(Spacer(1, 1.5 * mm))
        elif line == "---":
            story.append(Spacer(1, 3 * mm))
        elif line.startswith("# "):
            if not seen_main_title:
                seen_main_title = True
                # O título principal já aparece na capa. O parágrafo introdutório
                # anterior também é representado na capa e no quadro-resumo.
                story.clear()
                continue
            story += [PageBreak(), Paragraph(inline(line[2:]), styles["h1"])]
        elif line.startswith("## Passo "):
            m = re.match(r"## Passo (\d+)\s+[—-]\s+(.+)", line)
            if m:
                num, name = m.groups()
                badge = Table([[
                    Paragraph(num.zfill(2), ParagraphStyle("badge", fontName="Roadmap-Bold", fontSize=16,
                                                          textColor=colors.white, alignment=TA_CENTER)),
                    Paragraph(inline(name), styles["h2"]),
                ]], colWidths=[14 * mm, 160 * mm])
                badge.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (0, 0), BLUE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (0, 0), 2), ("RIGHTPADDING", (0, 0), (0, 0), 2),
                    ("TOPPADDING", (0, 0), (0, 0), 7), ("BOTTOMPADDING", (0, 0), (0, 0), 7),
                    ("LEFTPADDING", (1, 0), (1, 0), 7),
                ]))
                story.append(KeepTogether([Spacer(1, 3 * mm), badge]))
        elif line.startswith("## "):
            if seen_general_section:
                story.append(PageBreak())
            story.append(Paragraph(inline(line[3:]), styles["h1"]))
            seen_general_section = True
        elif line.startswith("### "):
            story.append(Paragraph(inline(line[4:]), styles["h3"]))
        elif line.startswith("**Resultado esperado:**"):
            story.append(Paragraph(inline(line), styles["result"]))
        elif line.startswith("> "):
            story.append(Paragraph(inline(line[2:]), styles["quote"]))
        elif re.match(r"^\d+\.\s", line):
            n, body = line.split(".", 1)
            story.append(Paragraph(f"<b>{n}.</b> {inline(body.strip())}", styles["number"]))
        elif line.startswith("- "):
            story.append(Paragraph("• " + inline(line[2:]), styles["bullet"]))
        else:
            story.append(Paragraph(inline(line), styles["body"]))
    return story


def main():
    register_fonts()
    styles = build_styles()
    text = SOURCE.read_text(encoding="utf-8")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(OUTPUT), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                          topMargin=22 * mm, bottomMargin=19 * mm, title="Plano de Implementação - Narrador IA PES 2021",
                          author="Liga Dus Cria")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates(PageTemplate(id="roadmap", frames=[frame], onPage=page_decor))
    story = []
    cover(story, styles)
    overview(story, styles)
    story.extend(markdown_to_story(text, styles))
    doc.build(story)
    print(OUTPUT)


if __name__ == "__main__":
    main()
