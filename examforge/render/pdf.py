"""PDF booklet: cover instructions, questions, answer sheet, answer key with origins, explanations."""
from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, KeepTogether, PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

from ..bank import Bank, Question
from ..target import Target
from . import common

L, D = "/usr/share/fonts/truetype/liberation/", "/usr/share/fonts/truetype/dejavu/"
# family → (regular, bold, italic, bold italic); the first complete set found is used
FONT_SETS = [
    {"Serif": [L + f"LiberationSerif-{v}.ttf" for v in ("Regular", "Bold", "Italic", "BoldItalic")],
     "Sans": [L + f"LiberationSans-{v}.ttf" for v in ("Regular", "Bold", "Italic", "BoldItalic")]},
    {"Serif": [D + "DejaVuSerif.ttf", D + "DejaVuSerif-Bold.ttf", D + "DejaVuSerif.ttf", D + "DejaVuSerif-Bold.ttf"],
     "Sans": [D + "DejaVuSans.ttf", D + "DejaVuSans-Bold.ttf", D + "DejaVuSans.ttf", D + "DejaVuSans-Bold.ttf"]},
]
_fonts: tuple[str, str] | None = None


def fonts() -> tuple[str, str]:
    """Register a serif and a sans family with accents; fall back to the PDF base fonts."""
    global _fonts
    if _fonts:
        return _fonts
    for fs in FONT_SETS:
        if all(Path(f).exists() for files in fs.values() for f in files):
            for fam, files in fs.items():
                names = [fam, f"{fam}-B", f"{fam}-I", f"{fam}-BI"]
                for name, f in zip(names, files):
                    pdfmetrics.registerFont(TTFont(name, f))
                pdfmetrics.registerFontFamily(fam, normal=names[0], bold=names[1], italic=names[2],
                                              boldItalic=names[3])
            _fonts = ("Serif", "Sans")
            return _fonts
    _fonts = ("Times-Roman", "Helvetica")
    return _fonts


def styles() -> dict[str, ParagraphStyle]:
    serif, sans = fonts()
    bold = sans + "-B" if sans == "Sans" else "Helvetica-Bold"
    serif_b = serif + "-B" if serif == "Serif" else "Times-Bold"
    grey = colors.HexColor("#555555")
    return {
        "title": ParagraphStyle("title", fontName=bold, fontSize=17, leading=21, alignment=TA_CENTER),
        "sub": ParagraphStyle("sub", fontName=sans, fontSize=10, leading=13, alignment=TA_CENTER, textColor=grey),
        "instr": ParagraphStyle("instr", fontName=sans, fontSize=9.5, leading=13),
        "section": ParagraphStyle("section", fontName=bold, fontSize=12, leading=15, spaceBefore=10, spaceAfter=6),
        "read": ParagraphStyle("read", fontName=sans, fontSize=9, leading=12, textColor=grey),
        "stitle": ParagraphStyle("stitle", fontName=serif_b, fontSize=11.5, leading=15, alignment=TA_CENTER,
                                 spaceAfter=4),
        "spar": ParagraphStyle("spar", fontName=serif, fontSize=10.5, leading=14, alignment=TA_JUSTIFY,
                               firstLineIndent=18, spaceAfter=3),
        "sattr": ParagraphStyle("sattr", fontName=serif, fontSize=9, leading=12, alignment=TA_JUSTIFY, textColor=grey),
        "stem": ParagraphStyle("stem", fontName=serif, fontSize=10.5, leading=14, alignment=TA_JUSTIFY, spaceAfter=3),
        "choice": ParagraphStyle("choice", fontName=serif, fontSize=10.5, leading=14, alignment=TA_JUSTIFY,
                                 leftIndent=26, firstLineIndent=-20, spaceAfter=1),
        "cell": ParagraphStyle("cell", fontName=sans, fontSize=8, leading=10),
        "expl": ParagraphStyle("expl", fontName=serif, fontSize=10, leading=13, alignment=TA_JUSTIFY, spaceAfter=6),
        "_sans": sans, "_bold": bold,
    }


def box(content, width: float, background: str = "#f4f2ec") -> Table:
    t = Table([[content]], colWidths=[width])
    t.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#999999")),
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(background)),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))
    return t


def text_flowables(text: str, style: ParagraphStyle, st: dict, width: float, prefix: str = "") -> list:
    """Paragraphs and `| a | b |` tables of a text; `prefix` (the question number) opens the first paragraph."""
    out = []
    for b in common.blocks(text):
        if isinstance(b, str):
            out.append(Paragraph(prefix + common.markup_html(b), style))
        else:
            cols = max(len(r) for r in b)
            rows = [[Paragraph(common.markup_html(c), st["cell"]) for c in r] + [""] * (cols - len(r)) for r in b]
            t = Table(rows, colWidths=[min(width / cols, 4 * cm)] * cols, repeatRows=1, hAlign="CENTER")
            t.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e3da")),
                ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#999999")), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]))
            out += [t, Spacer(1, 5)]
        prefix = ""
    return out


def answer_sheet(questions: list[Question], st: dict, width: float) -> Table:
    letters = max((len(q.choices) for q in questions), default=4)
    per_col = 25 if len(questions) > 25 else len(questions)
    cols = []
    for start in range(0, len(questions), per_col):
        rows = []
        for n in range(start, min(start + per_col, len(questions))):
            q = questions[n]
            rows.append([f"{n + 1:02d}"] + [f"( {c} )" if c in q.choices else "" for c in "ABCDEFGH"[:letters]])
        t = Table(rows, colWidths=[1 * cm] + [1.1 * cm] * letters, rowHeights=0.8 * cm)
        t.setStyle(TableStyle([
            ("FONT", (0, 0), (-1, -1), st["_sans"], 10), ("FONT", (0, 0), (0, -1), st["_bold"], 10),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LINEBELOW", (0, 0), (-1, -1), 0.3, colors.HexColor("#bbbbbb")),
        ]))
        cols.append(t)
    rows = [cols[i:i + 2] for i in range(0, len(cols), 2)]
    rows[-1] += [""] * (2 - len(rows[-1])) if len(cols) > 1 else []
    outer = Table(rows, colWidths=[width / max(len(rows[0]), 1)] * len(rows[0]))
    outer.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return outer


def render_pdf(path: Path, target: Target, bank: Bank, questions: list[Question], spec: dict | None = None) -> Path:
    spec = spec or {}
    lab = common.labels(target, spec.get("labels"))
    st = styles()
    width = A4[0] - 4 * cm
    title, subtitle = common.header_lines(target, spec, lab)
    story = [Paragraph(escape(title), st["title"]), Spacer(1, 3)]
    if subtitle:
        story.append(Paragraph(escape(subtitle), st["sub"]))
    story += [Spacer(1, 10), box([Paragraph(
        f"<b>{escape(lab['instructions'])}.</b> {escape(common.instructions(target, spec, lab, questions))}",
        st["instr"])], width)]

    spans = common.stimulus_spans(questions)
    section = None
    for i, q in enumerate(questions):
        s = common.section_of(q, target)
        if s is not None and s != section:
            section = s
            story.append(Paragraph(escape(target.sections[s]["title"]).upper(), st["section"]))
        if i in spans:
            sid, a, b = spans[i]
            stim = bank.stimuli[sid]
            read = lab["read_one"].format(a=f"{a:02d}") if a == b else lab["read_many"].format(a=f"{a:02d}",
                                                                                              b=f"{b:02d}")
            inner = [Paragraph(common.markup_html(stim.title), st["stitle"])] if stim.title else []
            inner += text_flowables(stim.body, st["spar"], st, width - 20)
            if stim.attribution:
                inner.append(Paragraph(common.markup_html(stim.attribution), st["sattr"]))
            story += [Paragraph(escape(read), st["read"]), Spacer(1, 4), box(inner, width, "#fafaf7"), Spacer(1, 6)]
        block = text_flowables(q.stem, st["stem"], st, width, f'<font name="{st["_bold"]}">{i + 1:02d}.</font> ')
        block += [Paragraph(f"<b>({k})</b> {common.markup_html(v)}", st["choice"]) for k, v in q.choices.items()]
        block.append(Spacer(1, 9))
        story.append(KeepTogether(block))

    story += [PageBreak(), Paragraph(escape(lab["answer_sheet"]), st["section"]), Spacer(1, 6),
              answer_sheet(questions, st, width)]

    story += [PageBreak(), Paragraph(escape(lab["answer_key"]), st["section"]), Spacer(1, 4)]
    rows = [[lab["col_n"], lab["col_answer"], lab["col_topic"], lab["col_origin"]]]
    for i, q in enumerate(questions, 1):
        rows.append([f"{i:02d}", q.answer or "–", Paragraph(escape(common.node_title(q, target)), st["cell"]),
                     Paragraph(escape(common.origin(q, lab)), st["cell"])])
    key = Table(rows, colWidths=[0.9 * cm, 1.1 * cm, 4.5 * cm, width - 6.5 * cm], repeatRows=1)
    key.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), st["_sans"], 8.5), ("FONT", (0, 0), (-1, 0), st["_bold"], 8.5),
        ("FONT", (1, 1), (1, -1), st["_bold"], 10), ("ALIGN", (0, 0), (1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6e3da")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f6f5f1")]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cccccc")),
    ]))
    story.append(key)

    explained = [(i, q) for i, q in enumerate(questions, 1) if q.explanation]
    if explained:
        story += [Spacer(1, 8), Paragraph(escape(lab["explanations"]), st["section"])]
        story += [Paragraph(f"<b>{i:02d} ({q.answer}).</b> {common.markup_html(q.explanation)}", st["expl"])
                  for i, q in explained]

    def footer(canvas, doc):
        canvas.saveState()
        canvas.setFont(st["_sans"], 8)
        canvas.setFillColor(colors.HexColor("#777777"))
        canvas.drawString(2 * cm, 1.2 * cm, title[:110])
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, lab["page"].format(n=doc.page))
        canvas.restoreState()

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = BaseDocTemplate(str(path), pagesize=A4, title=title, author="exam-forge", leftMargin=2 * cm,
                          rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm)
    doc.addPageTemplates([PageTemplate(frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height)],
                                       onPage=footer)])
    doc.build(story)
    return path
