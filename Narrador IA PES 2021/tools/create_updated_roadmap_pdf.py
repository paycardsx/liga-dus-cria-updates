from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(r"C:\Users\ALIENWARE\Documents\Jogos\Liga Dus Cria\Narrador IA PES 2021")
OUTPUT = ROOT / "output" / "pdf" / "Plano-de-Implementacao-Narrador-IA-PES-2021-Atualizado.pdf"

NAVY = colors.HexColor("#102A43")
BLUE = colors.HexColor("#1479C9")
CYAN = colors.HexColor("#11A7B5")
GREEN = colors.HexColor("#168A5B")
GREEN_BG = colors.HexColor("#E7F6EF")
AMBER = colors.HexColor("#C77A00")
AMBER_BG = colors.HexColor("#FFF4DC")
RED = colors.HexColor("#B53A42")
RED_BG = colors.HexColor("#FCEBED")
INK = colors.HexColor("#253746")
MUTED = colors.HexColor("#657887")
PALE = colors.HexColor("#EDF5FA")
LINE = colors.HexColor("#D7E3EB")
WHITE = colors.white


STEPS = [
    {
        "n": 1,
        "title": "Definir a primeira versão",
        "status": "CONCLUÍDO",
        "pct": 100,
        "done": "Escopo, eventos obrigatórios, formato JSON, prioridades e limites definidos.",
        "left": "Manter o escopo sob controle durante as próximas implementações.",
        "gate": "Documento de escopo aprovado e usado como referência.",
    },
    {
        "n": 2,
        "title": "Escolher a voz",
        "status": "PARCIAL",
        "pct": 75,
        "done": "Voz neural brasileira implementada, ouvida e confirmada no dispositivo padrão. A fila cancela falas antigas em chutes e gols.",
        "left": "Escolher e licenciar a voz definitiva; validar pronúncia, emoção, dispositivo selecionável e funcionamento offline.",
        "gate": "Voz final autorizada, aprovada e documentada.",
    },
    {
        "n": 3,
        "title": "Preparar o ambiente",
        "status": "CONCLUÍDO",
        "pct": 100,
        "done": ".NET, Python, Sider, ferramentas de captura, treino de visão, estrutura do projeto e controle de versões disponíveis.",
        "left": "Apenas manter versões e dependências registradas no instalador.",
        "gate": "Projetos compilam e ferramentas de diagnóstico executam.",
    },
    {
        "n": 4,
        "title": "Criar o monitor do PES 2021",
        "status": "CONCLUÍDO",
        "pct": 100,
        "done": "Abertura, PID, caminho, fechamento e encerramento seguro do monitor foram implementados e testados.",
        "left": "Levar o monitor para o serviço final iniciado pelo launcher.",
        "gate": "Teste automatizado e sessão real aprovados.",
    },
    {
        "n": 5,
        "title": "Captar dados básicos da partida",
        "status": "CONCLUÍDO",
        "pct": 100,
        "done": "Sider fornece IDs das equipes, placar, período e relógio. Pausa também é inferida por relógio, imagem e controle.",
        "left": "Generalizar nomes de equipes e mover replay/bola fora para os filtros do passo 9.",
        "gate": "Brasil x França validado com gol, pausa, retomada e segundo tempo.",
    },
    {
        "n": 6,
        "title": "Localizar jogadores e posse",
        "status": "EM ANDAMENTO",
        "pct": 65,
        "done": "A bola agora é localizada automaticamente em cada sessão por estrutura espelhada; controle e pausa estão calibrados; OCR contínuo dos dois HUDs e card de gol foi integrado.",
        "left": "Localizar posições dos jogadores, posse, último toque, goleiro, substituídos, replay e bola fora; validar a busca em cinco reinícios.",
        "gate": "Cinco reinícios e uma partida completa com bola e jogadores sem recalibração manual.",
    },
    {
        "n": 7,
        "title": "Criar banco de identificação",
        "status": "PARCIAL",
        "pct": 35,
        "done": "O beta carrega Team.bin e Player.bin do Sider ativo, transforma IDs em nomes e usa os nomes para validar o OCR do HUD.",
        "left": "Criar perfis dos quatro patches com pronúncia, apelidos, posição, origem e elencos alterados pelo EDIT/save.",
        "gate": "Todo ID visto em partida vira nome correto conforme patch e save ativos.",
    },
    {
        "n": 8,
        "title": "Criar detector de eventos",
        "status": "PARCIAL",
        "pct": 55,
        "done": "Passe, bola enfiada, lançamento, cruzamento e chute são confirmados por controle + movimento/altura da bola. Gol e período vêm do Sider; o card identifica o autor e a sequência estima assistência.",
        "left": "Confirmar recebedor e resultado do lance, defesa, trave, falta, cartões, substituição, impedimento e gol contra.",
        "gate": "Eventos estruturados coincidem com a gravação da partida e possuem evidência e confiança.",
    },
    {
        "n": 9,
        "title": "Eliminar eventos falsos",
        "status": "PARCIAL",
        "pct": 55,
        "done": "Narração é suspensa em pausa, menus e outra janela; relógio, imagem e controle arbitram o estado. Gols são deduplicados, comandos cancelados são descartados e a voz prioritária limpa a fila.",
        "left": "Bloquear replay e bola fora, validar transições de menu e medir falsos positivos em uma partida completa.",
        "gate": "Nenhum evento novo em pausa/replay/menu e nenhum gol duplicado.",
    },
    {
        "n": 10,
        "title": "Criar gerador de frases",
        "status": "PARCIAL",
        "pct": 70,
        "done": "Há centenas de variações para passes, lançamentos, cruzamentos, chutes, gols e períodos. O jogador reconhecido entra na frase e sacos embaralhados reduzem repetição.",
        "left": "Adicionar resultados dos lances, recebedor, gramática contextual e frases de defesa, falta, cartão, substituição e competição.",
        "gate": "Cada evento válido gera frase correta, natural e não repetitiva.",
    },
    {
        "n": 11,
        "title": "Criar contexto da partida",
        "status": "INICIAL",
        "pct": 25,
        "done": "O beta mantém equipes, placar, relógio, período e uma linha do tempo curta de passes, cruzamentos e chutes para relacionar gol e assistência provável.",
        "left": "Histórico de gols, assistências, chutes, cartões, substituições, ataques, destaques, fase, rodada e classificação.",
        "gate": "Comentários permanecem coerentes com toda a partida e competição.",
    },
    {
        "n": 12,
        "title": "Integrar inteligência artificial",
        "status": "NÃO INICIADO",
        "pct": 0,
        "done": "Ainda não existe gerador de comentários contextuais por IA.",
        "left": "Definir contrato de dados, proteção contra invenções, limite de resposta e uso em pré-jogo, intervalo e resumo.",
        "gate": "IA comenta somente fatos confirmados e possui fallback local.",
    },
    {
        "n": 13,
        "title": "Integrar texto em voz",
        "status": "PARCIAL",
        "pct": 75,
        "done": "Serviço neural, cache MP3, fila curta, fallback e botão de teste funcionam. Chute e gol cancelam geração e reprodução antigas, e a saída foi confirmada.",
        "left": "Streaming real, dispositivo selecionável, medição de atraso, modo offline final e tratamento ampliado de falhas.",
        "gate": "Reação prioritária toca no prazo e nenhuma frase velha fica acumulada.",
    },
    {
        "n": 14,
        "title": "Trabalhar emoção e áudio instantâneo",
        "status": "INICIAL",
        "pct": 20,
        "done": "Há cache, interrupção prioritária e instrução de estilo esportivo para a voz neural.",
        "left": "Reações pré-carregadas, níveis de emoção, grito de gol, normalização, transições e redução do som do jogo.",
        "gate": "Gol e lance perigoso soam imediatos, naturais e com volume uniforme.",
    },
    {
        "n": 15,
        "title": "Integrar ao launcher Liga Dus Cria",
        "status": "NÃO INICIADO",
        "pct": 0,
        "done": "O narrador existe separado; o launcher ainda não possui controles específicos de narração.",
        "left": "Ativação, voz, volume, emoção, dispositivo, local/online e início/encerramento automático por patch e save.",
        "gate": "Usuário abre apenas o Liga Dus Cria e todo o fluxo acontece sozinho.",
    },
    {
        "n": 16,
        "title": "Testar, instalar e finalizar",
        "status": "INICIAL",
        "pct": 25,
        "done": "Compilação está em zero erros/avisos; há autodiagnóstico, sessões Brasil x França, calibração do controle, OCR real e localização automática da bola comprovada na sessão atual.",
        "left": "Cinco reinícios, partidas completas, quatro patches, competições, prorrogação, pênaltis, replay, desempenho, offline e instalador.",
        "gate": "Matriz de aceitação aprovada e instalador reproduzível assinado ou verificado.",
    },
]


def register_fonts() -> None:
    fonts = Path(r"C:\Windows\Fonts")
    pdfmetrics.registerFont(TTFont("Plan", str(fonts / "segoeui.ttf")))
    pdfmetrics.registerFont(TTFont("Plan-Bold", str(fonts / "segoeuib.ttf")))
    pdfmetrics.registerFont(TTFont("Plan-Mono", str(fonts / "consola.ttf")))


def esc(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def make_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "cover_title": ParagraphStyle("cover_title", parent=base["Title"], fontName="Plan-Bold", fontSize=27, leading=32, textColor=WHITE, alignment=TA_LEFT),
        "cover_sub": ParagraphStyle("cover_sub", fontName="Plan", fontSize=12.5, leading=18, textColor=colors.HexColor("#DCEAF4")),
        "h1": ParagraphStyle("h1", fontName="Plan-Bold", fontSize=20, leading=24, textColor=NAVY, spaceBefore=4, spaceAfter=10),
        "h2": ParagraphStyle("h2", fontName="Plan-Bold", fontSize=14, leading=18, textColor=BLUE, spaceBefore=8, spaceAfter=5, keepWithNext=True),
        "h3": ParagraphStyle("h3", fontName="Plan-Bold", fontSize=10.8, leading=14, textColor=NAVY, spaceBefore=5, spaceAfter=3, keepWithNext=True),
        "body": ParagraphStyle("body", fontName="Plan", fontSize=9.4, leading=13.7, textColor=INK, spaceAfter=5),
        "small": ParagraphStyle("small", fontName="Plan", fontSize=8.2, leading=11.5, textColor=INK),
        "tiny": ParagraphStyle("tiny", fontName="Plan", fontSize=7.3, leading=9.7, textColor=INK),
        "bullet": ParagraphStyle("bullet", fontName="Plan", fontSize=9.2, leading=13.2, textColor=INK, leftIndent=12, firstLineIndent=-7, bulletIndent=4, spaceAfter=3),
        "note": ParagraphStyle("note", fontName="Plan", fontSize=9.3, leading=13.8, textColor=NAVY, leftIndent=8, rightIndent=8, borderColor=CYAN, borderWidth=0.8, borderPadding=8, backColor=PALE, spaceBefore=5, spaceAfter=7),
        "critical": ParagraphStyle("critical", fontName="Plan-Bold", fontSize=10, leading=14.5, textColor=colors.HexColor("#7C2229"), leftIndent=8, rightIndent=8, borderColor=RED, borderWidth=0.8, borderPadding=8, backColor=RED_BG, spaceBefore=5, spaceAfter=7),
        "center": ParagraphStyle("center", fontName="Plan-Bold", fontSize=9, leading=12, textColor=INK, alignment=TA_CENTER),
        "metric": ParagraphStyle("metric", fontName="Plan-Bold", fontSize=20, leading=23, textColor=NAVY, alignment=TA_CENTER),
        "metric_label": ParagraphStyle("metric_label", fontName="Plan", fontSize=8, leading=10, textColor=MUTED, alignment=TA_CENTER),
    }


def status_colors(status: str):
    if status == "CONCLUÍDO":
        return GREEN, GREEN_BG
    if status == "NÃO INICIADO":
        return RED, RED_BG
    return AMBER, AMBER_BG


def footer(canvas, doc) -> None:
    if doc.page == 1:
        return
    width, height = A4
    canvas.saveState()
    canvas.setFillColor(NAVY)
    canvas.rect(0, height - 15 * mm, width, 15 * mm, fill=1, stroke=0)
    canvas.setFillColor(WHITE)
    canvas.setFont("Plan-Bold", 8.5)
    canvas.drawString(17 * mm, height - 9.6 * mm, "NARRADOR IA PARA PES 2021")
    canvas.setFillColor(colors.HexColor("#72D5DC"))
    canvas.setFont("Plan", 8)
    canvas.drawRightString(width - 17 * mm, height - 9.6 * mm, "PLANO ATUALIZADO - 12/08/2026")
    canvas.setStrokeColor(LINE)
    canvas.line(17 * mm, 14 * mm, width - 17 * mm, 14 * mm)
    canvas.setFillColor(MUTED)
    canvas.setFont("Plan", 7.7)
    canvas.drawString(17 * mm, 8.8 * mm, "Auditoria baseada no código, documentos, modelos e testes existentes")
    canvas.drawRightString(width - 17 * mm, 8.8 * mm, f"Página {doc.page}")
    canvas.restoreState()


def add_bullets(story, styles, items: list[str]) -> None:
    for item in items:
        story.append(Paragraph("• " + esc(item), styles["bullet"]))


def section_title(story, styles, title: str, subtitle: str | None = None) -> None:
    story.append(Paragraph(esc(title), styles["h1"]))
    if subtitle:
        story.append(Paragraph(esc(subtitle), styles["body"]))


def cover(story, styles) -> None:
    story.append(Spacer(1, 28 * mm))
    kicker = Table([[Paragraph("PLANO DE IMPLEMENTAÇÃO ATUALIZADO", ParagraphStyle("kicker", fontName="Plan-Bold", fontSize=9.5, textColor=colors.HexColor("#F9C75F")))]], colWidths=[176 * mm], rowHeights=[10 * mm])
    kicker.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("LEFTPADDING", (0, 0), (-1, -1), 8 * mm), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(kicker)
    hero = Table([[Paragraph("Narrador por IA<br/>para PES 2021", styles["cover_title"]), Paragraph("16", ParagraphStyle("hero_num", fontName="Plan-Bold", fontSize=50, leading=52, textColor=WHITE, alignment=TA_CENTER))]], colWidths=[127 * mm, 49 * mm], rowHeights=[63 * mm])
    hero.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 9 * mm), ("LINEBEFORE", (1, 0), (1, 0), 1, colors.HexColor("#3C566E"))]))
    story.append(hero)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Auditoria do que já foi construído, lacunas reais, nova ordem de execução e critérios mensuráveis para alcançar a versão final.", ParagraphStyle("cover_body", fontName="Plan", fontSize=12.5, leading=18, textColor=NAVY)))
    story.append(Spacer(1, 13 * mm))
    meta = Table([
        ["SITUAÇÃO", "Beta híbrido funcional com bola automática, OCR de jogadores e voz neural"],
        ["PROGRESSO", "4 etapas concluídas, 10 parciais e 2 não iniciadas"],
        ["PRÓXIMO FOCO", "Passo 6 - validar reinícios e localizar jogadores, posse e último toque"],
        ["ATUALIZAÇÃO", "12 de agosto de 2026"],
    ], colWidths=[37 * mm, 139 * mm])
    meta.setStyle(TableStyle([("FONTNAME", (0, 0), (0, -1), "Plan-Bold"), ("FONTNAME", (1, 0), (1, -1), "Plan"), ("FONTSIZE", (0, 0), (-1, -1), 8.6), ("TEXTCOLOR", (0, 0), (0, -1), BLUE), ("TEXTCOLOR", (1, 0), (1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.extend([meta, PageBreak()])


def dashboard(story, styles) -> None:
    section_title(story, styles, "Resumo executivo", "O projeto já prova que a ideia funciona, mas ainda não atende ao critério de produto final.")
    metrics = Table([
        [Paragraph("4", styles["metric"]), Paragraph("10", styles["metric"]), Paragraph("2", styles["metric"]), Paragraph("64%", styles["metric"])],
        [Paragraph("etapas concluídas", styles["metric_label"]), Paragraph("etapas parciais", styles["metric_label"]), Paragraph("não iniciadas", styles["metric_label"]), Paragraph("estimativa por etapas iguais", styles["metric_label"])],
    ], colWidths=[44 * mm] * 4)
    metrics.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE), ("BOX", (0, 0), (-1, -1), 0.7, LINE), ("INNERGRID", (0, 0), (-1, -1), 0.5, LINE), ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, 1), (-1, 1), 10)]))
    story.extend([metrics, Spacer(1, 6 * mm)])
    story.append(Paragraph("A porcentagem é uma visão administrativa com etapas de peso igual. As etapas 6, 8, 15 e 16 exigem validação maior; portanto, 64% não significa que o produto já esteja pronto para distribuição.", styles["note"]))
    story.append(Paragraph("Conclusão da auditoria", styles["h2"]))
    story.append(Paragraph("A arquitetura híbrida está operando: Sider + memória do PES + imagem + HUD/OCR + controle. O beta acompanha placar e relógio, localiza a bola automaticamente, confirma comandos pela trajetória, reconhece nomes nos cartões e fala com prioridade. A lacuna central agora é descobrir posse, último toque e posições dos jogadores para confirmar recebedor e resultado de todos os lances.", styles["body"]))
    story.append(Paragraph("BLOQUEIO PRINCIPAL: localizar automaticamente o conjunto de jogadores, a posse e o último toque. A bola já não depende de endereço fixo, mas ainda falta provar a busca em cinco reinícios e usar esses dados para defesa, trave, falta, cartão, substituição e impedimento.", styles["critical"]))
    story.append(Paragraph("O que já pode ser demonstrado", styles["h2"]))
    add_bullets(story, styles, [
        "PES aberto/fechado, janela ativa, partida e pausa.",
        "Equipes por ID, placar, período e relógio pelo Sider.",
        "Gol confirmado e deduplicado pelo placar; OCR pós-gol procura o autor no cartão oficial.",
        "Controle calibrado e jogadas confirmadas pelo movimento, distância e altura da bola.",
        "Voz neural provisória, cache e frases variadas em um aplicativo beta.",
        "Bola encontrada automaticamente por duas cópias espelhadas da estrutura da sessão.",
    ])
    story.append(PageBreak())


def evidence(story, styles) -> None:
    section_title(story, styles, "Evidências verificadas", "Números e entregas encontradas no projeto atual.")
    rows = [
        ["Área", "Evidência", "Situação"],
        ["Partida", "Brasil ID 45 x França ID 8; 0-0, gol 1-0, período 1 e 2, relógio e pausa validados", "Aprovado"],
        ["Bola por visão", "108 quadros auditados; 81 com bola; precisão 71,69%; cobertura 76,47%; mAP50 82,61%", "Modelo inicial"],
        ["Bola por memória", "Busca automática em região privada de 64 KiB; X/Y/Z float32; solo ~0,11 m; duas cópias espelho", "Integrado; reinícios pendentes"],
        ["Controle", "14 botões digitais, 2 gatilhos e 4 eixos de analógicos calibrados", "Aprovado"],
        ["Comandos PES", "76 comandos catalogados por categoria", "Catálogo pronto"],
        ["HUD/OCR", "Leitor persistente integrado ao beta; testes reconheceram VINICIUS JUNIOR e K. MBAPPE; card pós-gol tem janela de 9 s", "Integrado; partida pendente"],
        ["Voz", "Voz neural brasileira, cache MP3, fila curta, cancelamento urgente e reprodução confirmada", "Beta funcional"],
        ["Launcher", "Nenhum controle próprio de narração encontrado", "Pendente"],
    ]
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row] for r, row in enumerate(rows)], colWidths=[31 * mm, 112 * mm, 33 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("GRID", (0, 0), (-1, -1), 0.45, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(table)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Leitura correta da situação", styles["h2"]))
    story.append(Paragraph("A existência de uma captura, de um modelo ou de uma frase não significa que o recurso esteja integrado e confiável em todas as partidas. Por isso o plano diferencia: concluído, parcial, inicial e não iniciado.", styles["note"]))
    story.append(Paragraph("O detector visual ainda precisa ser validado em partidas inéditas. A busca automática da bola e o OCR contínuo já estão no beta, porém a aceitação exige reiniciar o PES cinco vezes e jogar uma partida completa. A posição dos jogadores, posse e último toque continuam pendentes; por isso o projeto ainda não pode ser chamado de 100%.", styles["body"]))
    story.append(PageBreak())


def status_overview(story, styles) -> None:
    section_title(story, styles, "Situação das 16 etapas", "Visão compacta. Os detalhes e critérios aparecem nas páginas seguintes.")
    rows = [["Etapa", "Nome", "Status", "Progresso"]]
    for step in STEPS:
        rows.append([f"{step['n']:02d}", step["title"], step["status"], f"{step['pct']}%"])
    table_data = []
    for r, row in enumerate(rows):
        table_data.append([Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row])
    table = Table(table_data, colWidths=[19 * mm, 91 * mm, 42 * mm, 24 * mm], repeatRows=1)
    style = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (0, 1), (0, -1), "CENTER"), ("ALIGN", (2, 1), (-1, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 5.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5)]
    for row_index, step in enumerate(STEPS, 1):
        foreground, background = status_colors(step["status"])
        style.extend([("BACKGROUND", (2, row_index), (2, row_index), background), ("TEXTCOLOR", (2, row_index), (2, row_index), foreground)])
    table.setStyle(TableStyle(style))
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Regra da atualização: uma etapa só recebe 100% quando o critério de saída funciona depois de fechar e abrir o PES, em mais de uma partida e nos patches previstos.", styles["note"]))
    story.append(PageBreak())


def step_pages(story, styles) -> None:
    groups = [
        (0, 5, "Etapas 1 a 5 - fundação e telemetria"),
        (5, 9, "Etapas 6 a 9 - sensores e eventos"),
        (9, 11, "Etapas 10 e 11 - frases e contexto"),
        (11, 13, "Etapas 12 e 13 - inteligência artificial e voz"),
        (13, 16, "Etapas 14 a 16 - áudio final, launcher e distribuição"),
    ]
    for start, end, title in groups:
        section_title(story, styles, title)
        for step in STEPS[start:end]:
            foreground, background = status_colors(step["status"])
            header = Table([[Paragraph(f"{step['n']:02d}", ParagraphStyle("badge", fontName="Plan-Bold", fontSize=14, textColor=WHITE, alignment=TA_CENTER)), Paragraph(f"<b>{esc(step['title'])}</b>", styles["body"]), Paragraph(f"<b>{esc(step['status'])} - {step['pct']}%</b>", ParagraphStyle("status", fontName="Plan-Bold", fontSize=8, textColor=foreground, alignment=TA_CENTER))]], colWidths=[13 * mm, 113 * mm, 50 * mm], rowHeights=[10 * mm])
            header.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), BLUE), ("BACKGROUND", (2, 0), (2, 0), background), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (1, 0), (1, 0), 7), ("BOX", (0, 0), (-1, -1), 0.5, LINE)]))
            details = Table([
                [Paragraph("<b>Já feito</b>", styles["tiny"]), Paragraph(esc(step["done"]), styles["tiny"])],
                [Paragraph("<b>Falta</b>", styles["tiny"]), Paragraph(esc(step["left"]), styles["tiny"])],
                [Paragraph("<b>Concluir quando</b>", styles["tiny"]), Paragraph(esc(step["gate"]), styles["tiny"])],
            ], colWidths=[30 * mm, 146 * mm])
            details.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.35, LINE), ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F6F9")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5)]))
            story.append(KeepTogether([header, details, Spacer(1, 4 * mm)]))
        story.append(PageBreak())


def blocker_page(story, styles) -> None:
    section_title(story, styles, "O caminho crítico para chegar a 100%", "Estas tarefas precisam ser feitas nesta ordem porque cada uma alimenta as seguintes.")
    items = [
        ("1", "Homologar a leitura da bola", "A busca automática já funciona; repetir em cinco reinícios e validar solo, bolas altas e movimento por uma partida completa."),
        ("2", "Localizar jogadores e posse", "Ler posições, jogador controlado, posse, último toque, goleiro e substituições, sempre em modo somente leitura."),
        ("3", "Aumentar a confiança do HUD", "O OCR já roda ao vivo; validar nomes, mudanças de jogador e cartão de gol em diferentes placares e resoluções."),
        ("4", "Montar perfis por patch", "Converter IDs em nomes, pronúncias e equipes para Patch 2026, Lendas, Brasil Clássico e Lendas + Seleções 2026."),
        ("5", "Completar os eventos", "Confirmar recebedor, resultado do chute, defesa, trave, falta, cartão, substituição, impedimento e gol contra."),
        ("6", "Concluir filtros", "Adicionar replay, bola fora, vantagem e transições de competição à máquina de estados já usada para pausa, foco e duplicações."),
        ("7", "Finalizar narração e distribuição", "Contexto completo, IA segura, emoção, launcher, instalador e bateria de homologação."),
    ]
    for number, title, description in items:
        box = Table([[Paragraph(number, ParagraphStyle("phase_num", fontName="Plan-Bold", fontSize=16, textColor=WHITE, alignment=TA_CENTER)), Paragraph(f"<b>{esc(title)}</b><br/>{esc(description)}", styles["body"])]], colWidths=[14 * mm, 162 * mm])
        box.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), BLUE), ("BOX", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (1, 0), (1, 0), 8), ("RIGHTPADDING", (1, 0), (1, 0), 8), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        story.extend([box, Spacer(1, 3 * mm)])
    story.append(Paragraph("A voz definitiva e a IA devem ser finalizadas depois que os eventos estiverem confiáveis. Uma voz muito natural narrando um evento errado continua sendo uma narração errada.", styles["critical"]))
    story.append(PageBreak())


def revised_sequence(story, styles) -> None:
    section_title(story, styles, "Plano revisado de execução", "O próximo trabalho passa a ser organizado em seis blocos verificáveis.")
    phases = [
        ["A", "Sensores estáveis", "Passo 6", "Bola após reinício; jogadores; posse; último toque; replay; bola fora; OCR e visão ao vivo.", "Log completo de uma partida com dados persistentes."],
        ["B", "Identificação por patch", "Passo 7", "Perfis dos quatro patches, times, elencos, nomes narrados e pronúncias.", "Nenhum ID desconhecido em partidas de teste."],
        ["C", "Eventos confiáveis", "Passos 8 e 9", "Máquina de estados, confirmação por múltiplas fontes, resultados dos lances e bloqueio de falsos eventos.", "Relatório de precisão aprovado contra vídeo."],
        ["D", "Narração completa", "Passos 10 a 14", "Frases, memória da partida, comentários de IA, voz com prioridades e emoções instantâneas.", "Partida inteira narrada sem fila atrasada."],
        ["E", "Launcher e instalador", "Passo 15", "Configuração por patch/save, voz, volume, dispositivo, online/local e ciclo automático.", "Um clique inicia e fecha todos os serviços."],
        ["F", "Homologação", "Passo 16", "Testes nos patches, competições e exceções; desempenho; offline; atualização e recuperação.", "Matriz de aceite 100% aprovada."],
    ]
    rows = [["Bloco", "Objetivo", "Etapas", "Trabalho", "Saída obrigatória"]] + phases
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["tiny"]) for c in row] for r, row in enumerate(rows)], colWidths=[12 * mm, 31 * mm, 24 * mm, 67 * mm, 42 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 1), (0, -1), "CENTER"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5)]))
    story.append(table)
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Próxima entrega recomendada", styles["h2"]))
    story.append(Paragraph("Concluir o Bloco A antes de expandir para eventos novos. A primeira meta é abrir e fechar o PES cinco vezes e comprovar a busca automática já integrada. Em seguida, repetir a descoberta para jogadores, posse e último toque.", styles["note"]))
    story.append(PageBreak())


def sensor_acceptance(story, styles) -> None:
    section_title(story, styles, "Critérios de conclusão dos sensores", "O Passo 6 só será considerado concluído quando todos os itens abaixo estiverem comprovados.")
    rows = [
        ["Dado", "Fonte preferencial", "Fallback", "Teste obrigatório"],
        ["Bola X/Y/Z", "Memória estável", "Visão", "5 reinícios + partida completa"],
        ["Jogadores X/Z", "Memória", "Visão/cursor", "22 jogadores e substitutos coerentes"],
        ["Jogador controlado", "Memória", "HUD + cursor", "Trocas manuais e automáticas"],
        ["Posse", "Memória + proximidade", "HUD + trajetória", "Disputas, goleiro e bola solta"],
        ["Último toque", "Memória/histórico", "Controle + HUD + trajetória", "Passes, cortes e rebotes"],
        ["Replay", "Estado do jogo", "Visão/HUD", "Nenhuma nova jogada durante replay"],
        ["Bola fora", "Estado/posição", "Visão + relógio", "Lateral, tiro de meta e escanteio"],
        ["Substituição", "Estado do elenco", "Card HUD", "Entrada, saída e nome corretos"],
    ]
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row] for r, row in enumerate(rows)], colWidths=[37 * mm, 42 * mm, 48 * mm, 49 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(table)
    story.append(PageBreak())
    section_title(story, styles, "Regra de confiança híbrida", "Como combinar Sider, memória, visão, HUD/OCR e controle sem inventar acontecimentos.")
    add_bullets(story, styles, [
        "Um dado muito confiável pode confirmar sozinho, como o placar fornecido pelo Sider.",
        "Dados menos confiáveis precisam da concordância de duas fontes independentes.",
        "Quando as fontes discordarem, o narrador deve ficar em silêncio ou usar uma frase sem nome, nunca inventar.",
        "Toda observação deve ter horário, fonte, confiança e validade máxima.",
        "O vídeo e o log estruturado devem permitir reproduzir por que cada evento foi anunciado.",
    ])
    story.append(PageBreak())


def event_acceptance(story, styles) -> None:
    section_title(story, styles, "Eventos obrigatórios da versão 1", "Lista oficial revisada e o que cada evento precisa conter.")
    rows = [
        ["Evento", "Campos mínimos", "Estado atual"],
        ["Início/fim", "equipes, competição, fase, horário", "Início parcial; fim precisa validar"],
        ["Posse", "jogador, equipe, posição", "Pendente"],
        ["Passe", "autor, recebedor, tipo, sucesso", "Autor/tipo confirmados; recebedor pendente"],
        ["Cruzamento", "autor, origem, alvo, resultado", "Autor e tipo híbridos; alvo/resultado pendentes"],
        ["Chute", "autor, posição, direção, resultado", "Autor e trajetória híbridos; resultado pendente"],
        ["Defesa", "goleiro, autor do chute, tipo", "Pendente"],
        ["Trave", "autor, poste/travessão, continuidade", "Pendente"],
        ["Gol", "autor, equipe, minuto, placar", "Gol integrado; OCR do autor aguarda teste real"],
        ["Assistência", "autor do passe, autor do gol", "Estimativa conservadora integrada; validação pendente"],
        ["Falta/pênalti", "autor, vítima, local, decisão", "Pendente"],
        ["Cartão", "jogador, cor, motivo", "Pendente"],
        ["Substituição", "quem sai, quem entra, equipe", "HUD prototipado"],
        ["Intervalo/período", "período, placar, resumo", "Mudança detectada"],
    ]
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row] for r, row in enumerate(rows)], colWidths=[34 * mm, 88 * mm, 54 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    story.append(table)
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Eventos opcionais podem ser adicionados depois: dribles específicos, tipos de desarme, táticas, domínio territorial e comentários históricos. Eles não devem atrasar os eventos obrigatórios.", styles["note"]))
    story.append(PageBreak())


def voice_context_page(story, styles) -> None:
    section_title(story, styles, "Narração, contexto e voz - o que falta")
    story.append(Paragraph("Gerador local", styles["h2"]))
    add_bullets(story, styles, [
        "Receber eventos estruturados, nunca interpretar diretamente botões soltos.",
        "Inserir jogador, equipe, minuto, posição e resultado do lance.",
        "Variar construção e lembrar as últimas frases usadas.",
        "Permitir estilos de frequência: essencial, equilibrado e detalhado.",
        "Priorizar gol, pênalti, chute perigoso e defesa sobre posse e passe.",
    ])
    story.append(Paragraph("Contexto da partida e competição", styles["h2"]))
    add_bullets(story, styles, [
        "Guardar linha do tempo de gols, assistências, chutes, cartões, substituições e defesas.",
        "Ler competição, rodada, grupo, ida/volta, tabela e classificados quando esses dados estiverem disponíveis.",
        "Separar partidas do usuário e partidas simuladas pela CPU.",
        "Salvar o contexto de uma Copa para comentar resultados e classificação entre jogos.",
    ])
    story.append(Paragraph("IA e voz", styles["h2"]))
    add_bullets(story, styles, [
        "Usar IA somente em falas longas: pré-jogo, intervalo, análise e resumo.",
        "Proibir nomes, placares e estatísticas que não estejam no pacote de fatos confirmados.",
        "Pré-carregar reações curtas para reduzir a sensação de atraso.",
        "Cancelar falas antigas quando acontecer um lance prioritário.",
        "Permitir voz local sem internet e voz online opcional.",
        "Usar apenas voz própria, contratada ou licenciada; não imitar pessoa real sem autorização.",
    ])
    story.append(Paragraph("A voz atual prova a reprodução, mas ainda não prova baixa latência durante 90 minutos, prioridades entre eventos ou emoção sincronizada com a jogada.", styles["critical"]))
    story.append(PageBreak())


def launcher_page(story, styles) -> None:
    section_title(story, styles, "Integração final ao Liga Dus Cria")
    story.append(Paragraph("O launcher atual possui infraestrutura de patches, saves e instaladores, mas a auditoria não encontrou uma seção específica do Narrador IA. A integração deverá ser feita apenas quando o serviço de narração estiver estável.", styles["body"]))
    rows = [
        ["Configuração", "Comportamento esperado"],
        ["Ativar Narração IA", "Liga ou desliga o serviço antes de abrir o PES"],
        ["Patch e save", "Carrega automaticamente o perfil de IDs e nomes correspondente"],
        ["Voz", "Seleciona voz autorizada local ou online"],
        ["Volume", "Controla somente a narração"],
        ["Frequência", "Essencial, equilibrada ou detalhada"],
        ["Emoção", "Baixa, normal ou alta"],
        ["Dispositivo", "Escolhe fone, caixa ou saída padrão"],
        ["Teste", "Toca uma frase sem iniciar o jogo"],
        ["Ciclo automático", "Inicia narrador, Sider e PES; encerra serviços ao fechar"],
        ["Diagnóstico", "Mostra fontes ativas, confiança e falhas sem termos técnicos excessivos"],
    ]
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row] for r, row in enumerate(rows)], colWidths=[55 * mm, 121 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(table)
    story.append(Spacer(1, 7 * mm))
    story.append(Paragraph("Perfis obrigatórios", styles["h2"]))
    add_bullets(story, styles, ["Patch 2026", "Patch Lendas", "Brasil Clássico", "Lendas + Seleções 2026"])
    story.append(Paragraph("Cada perfil precisa identificar executável/Sider, banco de jogadores, save ativo, tabela de equipes e recursos de HUD. O narrador não deve misturar IDs de patches diferentes.", styles["note"]))
    story.append(PageBreak())


def test_matrix(story, styles) -> None:
    section_title(story, styles, "Matriz de homologação", "A versão final deve ser aprovada com gravação e log para comparação.")
    rows = [
        ["Grupo", "Casos mínimos"],
        ["Patches", "5 partidas completas em cada um dos 4 perfis planejados"],
        ["Modos", "Amistoso, Copa/Liga, clubes e seleções"],
        ["Períodos", "1º tempo, intervalo, 2º tempo, acréscimos, prorrogação e pênaltis"],
        ["Gols", "Normal, rebote, contra, pênalti, falta, cabeçada e anulado"],
        ["Disciplina", "Falta, vantagem, amarelo, segundo amarelo, vermelho e pênalti"],
        ["Interrupções", "Pausa, replay, menu, troca de janela, bola fora e reinício da partida"],
        ["Elenco", "Substituição, goleiro, jogadores repetidos entre patches e nomes com acento"],
        ["Áudio", "Dispositivo mudado, offline, internet lenta, voz indisponível e fila cheia"],
        ["Estabilidade", "90 minutos, fechamento inesperado do PES e nova partida sem fechar o narrador"],
    ]
    table = Table([[Paragraph(f"<b>{esc(str(c))}</b>" if r == 0 else esc(str(c)), styles["small"]) for c in row] for r, row in enumerate(rows)], colWidths=[42 * mm, 134 * mm], repeatRows=1)
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), WHITE), ("GRID", (0, 0), (-1, -1), 0.4, LINE), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, colors.HexColor("#F7FAFC")]), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(table)
    story.append(PageBreak())
    section_title(story, styles, "Metas recomendadas de homologação", "Limites objetivos para decidir se a versão está realmente pronta.")
    add_bullets(story, styles, [
        "Equipes, relógio e placar corretos em 100% das amostras.",
        "Nenhum gol perdido ou duplicado na matriz final.",
        "Autor do gol correto em pelo menos 98% e assistência em pelo menos 95% dos casos aplicáveis.",
        "Precisão mínima de 95% para chute, defesa, trave, falta, cartão e substituição.",
        "Precisão mínima de 90% para passe e recebedor; o sistema pode deixar de narrar casos duvidosos.",
        "Reação curta pré-carregada em até 300 ms e continuação falada sem fila antiga.",
        "Zero narração de nova jogada durante pausa, menu ou replay.",
        "Nenhuma alteração na memória ou no resultado do PES: leitura somente.",
    ])
    story.append(PageBreak())


def definition_done(story, styles) -> None:
    section_title(story, styles, "Definição de 100% concluído")
    story.append(Paragraph("O projeto será considerado finalizado somente quando o usuário puder executar o fluxo abaixo sem calibração, janelas extras ou correção manual.", styles["body"]))
    flow = [
        "Abrir o Liga Dus Cria",
        "Escolher patch e save",
        "Ativar o Narrador IA e escolher a voz",
        "Iniciar o PES",
        "Jogar uma partida completa",
        "Ouvir jogadores, lances, gols e contexto corretos",
        "Fechar o PES e encerrar todos os serviços automaticamente",
    ]
    for index, item in enumerate(flow, 1):
        row = Table([[Paragraph(str(index), ParagraphStyle("flow_n", fontName="Plan-Bold", fontSize=15, textColor=WHITE, alignment=TA_CENTER)), Paragraph(esc(item), styles["body"])]], colWidths=[14 * mm, 162 * mm])
        row.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), GREEN), ("BOX", (0, 0), (-1, -1), 0.5, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (1, 0), (1, 0), 8), ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        story.extend([row, Spacer(1, 3 * mm)])
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Estado atual: ainda não atende a essa definição. O beta precisa ser iniciado separadamente e ainda não identifica posse, recebedor e resultado de todos os lances. A bola automática e o OCR de autor já foram integrados, mas precisam passar pela homologação em reinícios e partidas completas.", styles["critical"]))
    story.append(PageBreak())


def next_action(story, styles) -> None:
    section_title(story, styles, "Próximo passo oficial", "Retomada recomendada do desenvolvimento")
    story.append(Paragraph("PASSO 6E - homologar a bola automática e descobrir os dados dos jogadores", ParagraphStyle("next", fontName="Plan-Bold", fontSize=17, leading=22, textColor=BLUE, spaceAfter=10)))
    story.append(Paragraph("Sequência imediata", styles["h2"]))
    tasks = [
        "Reiniciar o PES e comprovar a busca automática da bola em pelo menos cinco sessões.",
        "Registrar região, estabilidade, tempo de localização e qualquer relocalização em cada sessão.",
        "Validar o novo tratamento de cópias espelhadas durante bolas rápidas.",
        "Validar bola no chão, no ar e em movimento durante uma partida completa.",
        "Usar a bola estável para localizar o conjunto de jogadores próximos.",
        "Descobrir jogador controlado, posse e último toque.",
        "Registrar tudo em log sincronizado com vídeo, controle e Sider.",
        "Validar o OCR já integrado em passes, chutes, gol e assistência provável.",
    ]
    add_bullets(story, styles, tasks)
    story.append(Paragraph("Entrega esperada deste passo", styles["h2"]))
    story.append(Paragraph("Uma janela ou log mostrando, depois de fechar e abrir o PES: equipes, placar, relógio, bola X/Y/Z, jogador controlado, jogador com a posse e último toque. Todos os valores devem acompanhar a partida sem recalibração manual.", styles["note"]))
    story.append(Paragraph("O que não fazer agora", styles["h2"]))
    add_bullets(story, styles, [
        "Não aumentar a quantidade de eventos antes de confirmar os sensores restantes.",
        "Não integrar ao launcher enquanto o beta exigir calibração manual.",
        "Não chamar o projeto de 100% enquanto autor, assistência, defesa, falta, cartão e substituição estiverem pendentes.",
        "Não usar a voz ou o rosto de uma pessoa real sem autorização adequada.",
    ])
    story.append(Spacer(1, 5 * mm))
    story.append(Paragraph("Este documento substitui o roteiro anterior como referência de andamento. O plano original continua útil como visão das 16 etapas, mas os percentuais e os próximos trabalhos devem seguir esta auditoria atualizada.", styles["body"]))


def build() -> None:
    register_fonts()
    styles = make_styles()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(OUTPUT), pagesize=A4, leftMargin=17 * mm, rightMargin=17 * mm, topMargin=21 * mm, bottomMargin=19 * mm, title="Plano Atualizado - Narrador IA PES 2021", author="Liga Dus Cria")
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="main")
    doc.addPageTemplates(PageTemplate(id="plan", frames=[frame], onPage=footer))
    story = []
    cover(story, styles)
    dashboard(story, styles)
    evidence(story, styles)
    status_overview(story, styles)
    step_pages(story, styles)
    blocker_page(story, styles)
    revised_sequence(story, styles)
    sensor_acceptance(story, styles)
    event_acceptance(story, styles)
    voice_context_page(story, styles)
    launcher_page(story, styles)
    test_matrix(story, styles)
    definition_done(story, styles)
    next_action(story, styles)
    doc.build(story)
    print(OUTPUT)


if __name__ == "__main__":
    build()
