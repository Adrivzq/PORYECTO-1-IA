from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

TEAL = RGBColor(0x0E, 0xA5, 0xA4)
INK = RGBColor(0x0E, 0x1A, 0x1F)
GRAY = RGBColor(0x5F, 0x72, 0x78)
BLUE = RGBColor(0x2F, 0x80, 0xED)
FONT = "Calibri"


def shade(cell, hex_fill: str) -> None:
    props = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    props.append(shd)


def cell_margins(table, top=60, bottom=60, left=100, right=100) -> None:
    props = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for side, value in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")
        margins.append(node)
    props.append(margins)


def set_borders(table, color="D5DFE1", size=4) -> None:
    props = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = OxmlElement(f"w:{edge}")
        node.set(qn("w:val"), "single")
        node.set(qn("w:sz"), str(size))
        node.set(qn("w:color"), color)
        borders.append(node)
    props.append(borders)


def add_field(paragraph, instruction: str) -> None:
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, instruction), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            node = OxmlElement("w:fldChar")
            node.set(qn("w:fldCharType"), kind)
        elif text == instruction:
            node = OxmlElement("w:instrText")
            node.set(qn("xml:space"), "preserve")
            node.text = instruction
        else:
            node = OxmlElement("w:t")
            node.text = text
        run._r.append(node)


LABELS = {
    "es": {"table": "Tabla", "figure": "Figura", "page": "Página ", "toc": "Índice",
           "toc_hint": "El índice se actualiza al abrir el documento en Word (Referencias → Actualizar tabla).",
           "author": "Equipo Proyecto 1 - IA & Big Data"},
    "en": {"table": "Table", "figure": "Figure", "page": "Page ", "toc": "Contents",
           "toc_hint": "The table of contents updates when the document is opened in Word (References → Update table).",
           "author": "Project 1 team - AI & Big Data"},
}


class Doc:
    def __init__(self, title: str, header_text: str, lang: str = "es"):
        self.lang = lang
        self.labels = LABELS[lang]
        self.doc = Document()
        self.figure_no = 0
        self.table_no = 0
        section = self.doc.sections[0]
        section.page_width, section.page_height = Cm(21.0), Cm(29.7)
        section.left_margin = section.right_margin = Cm(2.2)
        section.top_margin, section.bottom_margin = Cm(2.2), Cm(2.0)
        self.width_cm = 21.0 - 4.4
        self._styles()
        header = section.header.paragraphs[0]
        header.text = header_text
        header.runs[0].font.size = Pt(8.5)
        header.runs[0].font.color.rgb = GRAY
        footer = section.footer.paragraphs[0]
        footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        run = footer.add_run(self.labels["page"])
        run.font.size = Pt(8.5)
        run.font.color.rgb = GRAY
        add_field(footer, "PAGE")
        settings = self.doc.settings.element
        update = OxmlElement("w:updateFields")
        update.set(qn("w:val"), "true")
        settings.append(update)
        self.doc.core_properties.title = title
        self.doc.core_properties.author = self.labels["author"]

    def _styles(self) -> None:
        styles = self.doc.styles
        normal = styles["Normal"]
        normal.font.name = FONT
        normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        normal.font.size = Pt(10.5)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.12
        specs = {"Heading 1": (20, TEAL, 18, 8), "Heading 2": (14, INK, 14, 5), "Heading 3": (11.5, BLUE, 10, 3)}
        for name, (size, color, before, after) in specs.items():
            style = styles[name]
            style.font.name = FONT
            style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
            style.element.rPr.rFonts.set(qn("w:ascii"), FONT)
            style.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
            style.font.size = Pt(size)
            style.font.bold = True
            style.font.color.rgb = color
            style.paragraph_format.space_before = Pt(before)
            style.paragraph_format.space_after = Pt(after)
            style.paragraph_format.keep_with_next = True
        for name in ("List Bullet", "List Number"):
            styles[name].font.name = FONT
            styles[name].paragraph_format.space_after = Pt(3)

    def h1(self, text: str, page_break=True) -> None:
        if page_break:
            self.page_break()
        self.doc.add_heading(text, level=1)

    def h2(self, text: str) -> None:
        self.doc.add_heading(text, level=2)

    def h3(self, text: str) -> None:
        self.doc.add_heading(text, level=3)

    def p(self, text: str = "", bold=False, italic=False, size=None, color=None, align=None, after=None) -> None:
        paragraph = self.doc.add_paragraph()
        self._runs(paragraph, text, bold, italic, size, color)
        if align:
            paragraph.alignment = align
        if after is not None:
            paragraph.paragraph_format.space_after = Pt(after)

    def _runs(self, paragraph, text, bold=False, italic=False, size=None, color=None) -> None:
        parts = text.split("**")
        for i, part in enumerate(parts):
            if not part:
                continue
            run = paragraph.add_run(part)
            run.bold = bold or i % 2 == 1
            run.italic = italic
            if size:
                run.font.size = Pt(size)
            if color:
                run.font.color.rgb = color

    def bullets(self, items, numbered=False) -> None:
        style = "List Number" if numbered else "List Bullet"
        for item in items:
            paragraph = self.doc.add_paragraph(style=style)
            self._runs(paragraph, item)

    def page_break(self) -> None:
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def callout(self, title: str, text: str, fill="E8F6F6", bar="0EA5A4") -> None:
        table = self.doc.add_table(rows=1, cols=1)
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        cell = table.rows[0].cells[0]
        shade(cell, fill)
        cell_margins(table, 110, 110, 180, 160)
        borders = OxmlElement("w:tcBorders")
        left = OxmlElement("w:left")
        left.set(qn("w:val"), "single")
        left.set(qn("w:sz"), "24")
        left.set(qn("w:color"), bar)
        borders.append(left)
        cell._tc.get_or_add_tcPr().append(borders)
        paragraph = cell.paragraphs[0]
        run = paragraph.add_run(title)
        run.bold = True
        run.font.color.rgb = TEAL
        paragraph.paragraph_format.space_after = Pt(2)
        body = cell.add_paragraph()
        self._runs(body, text)
        body.paragraph_format.space_after = Pt(0)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(2)

    def table(self, headers, rows, widths=None, caption=None, font=9, header_fill="0EA5A4", align_right=()) -> None:
        if caption:
            self.table_no += 1
            self._caption(f"{self.labels['table']} {self.table_no}. {caption}", before=True)
        table = self.doc.add_table(rows=1, cols=len(headers))
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        table.autofit = False
        set_borders(table)
        cell_margins(table)
        widths = widths or [self.width_cm / len(headers)] * len(headers)
        for i, header in enumerate(headers):
            cell = table.rows[0].cells[i]
            shade(cell, header_fill)
            cell.width = Cm(widths[i])
            run = cell.paragraphs[0].add_run(header)
            run.bold = True
            run.font.size = Pt(font)
            run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            cell.paragraphs[0].paragraph_format.space_after = Pt(0)
        for r, row in enumerate(rows):
            cells = table.add_row().cells
            for i, value in enumerate(row):
                cells[i].width = Cm(widths[i])
                if r % 2 == 1:
                    shade(cells[i], "F3F8F8")
                paragraph = cells[i].paragraphs[0]
                paragraph.paragraph_format.space_after = Pt(0)
                self._runs(paragraph, str(value), size=font)
                if i in align_right:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        trpr = table.rows[0]._tr.get_or_add_trPr()
        header_flag = OxmlElement("w:tblHeader")
        header_flag.set(qn("w:val"), "true")
        trpr.append(header_flag)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(4)

    def _caption(self, text: str, before=False) -> None:
        paragraph = self.doc.add_paragraph()
        run = paragraph.add_run(text)
        run.italic = True
        run.font.size = Pt(9)
        run.font.color.rgb = GRAY
        paragraph.paragraph_format.space_after = Pt(4 if before else 10)
        paragraph.paragraph_format.keep_with_next = before

    def figure(self, path: Path, caption: str, width_cm: float | None = None) -> None:
        if not Path(path).exists():
            return
        self.figure_no += 1
        paragraph = self.doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        paragraph.paragraph_format.keep_with_next = True
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.add_run().add_picture(str(path), width=Cm(width_cm or self.width_cm))
        caption_p = self.doc.add_paragraph()
        caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = caption_p.add_run(f"{self.labels['figure']} {self.figure_no}. {caption}")
        run.italic = True
        run.font.size = Pt(9)
        run.font.color.rgb = GRAY
        caption_p.paragraph_format.space_after = Pt(10)

    def toc(self) -> None:
        self.p(self.labels["toc"], bold=True, size=20, color=TEAL)
        paragraph = self.doc.add_paragraph()
        add_field(paragraph, 'TOC \\o "1-2" \\h \\z \\u')
        self.p(self.labels["toc_hint"],
               italic=True, size=8.5, color=GRAY)

    def cover(self, kicker: str, title: str, subtitle: str, meta: list) -> None:
        for _ in range(3):
            self.p("")
        self.p(kicker.upper(), bold=True, size=11, color=TEAL, after=4)
        self.p(title, bold=True, size=34, color=INK, after=4)
        self.p(subtitle, size=15, color=GRAY, after=22)
        bar = self.doc.add_table(rows=1, cols=1)
        shade(bar.rows[0].cells[0], "0EA5A4")
        bar.rows[0].height = Cm(0.18)
        self.p("")
        for label, value in meta:
            paragraph = self.doc.add_paragraph()
            run = paragraph.add_run(f"{label}   ")
            run.bold = True
            run.font.color.rgb = TEAL
            paragraph.add_run(value)
            paragraph.paragraph_format.space_after = Pt(3)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.doc.save(str(path))
