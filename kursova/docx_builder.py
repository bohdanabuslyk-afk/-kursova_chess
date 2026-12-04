"""Мінімальний генератор .docx (WordprocessingML) без сторонніх бібліотек.

Оформлення за методичними вказівками ФЕКТ ЛНУ: А4, поля 25/10/20/20 мм, Times New Roman 14,
інтервал 1,5, абзац 1,25 см, номер сторінки праворуч угорі, заголовки розділів з нової сторінки.
"""
from __future__ import annotations

import re
import struct
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

TW = 567 / 10  # twips на мм
PAGE_W, PAGE_H = 11906, 16838
M_LEFT, M_RIGHT, M_TOP, M_BOTTOM = round(25 * TW), round(10 * TW), round(20 * TW), round(20 * TW)
TEXT_W = PAGE_W - M_LEFT - M_RIGHT
INDENT = 709  # 1,25 см
LINE = 360    # 1,5 інтервалу
EMU_PER_CM = 360000


def png_size(path: Path) -> tuple[int, int]:
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


# ---------------------------------------------------------------- inline-розмітка
_TOKEN = re.compile(r"(\*\*.+?\*\*|\*.+?\*|\^\{.+?\}|_\{.+?\}|`.+?`)")


def runs(text: str, size: int | None = None, bold: bool = False, font: str | None = None) -> str:
    """**жирний**, *курсив*, ^{верхній}, _{нижній}, `моноширинний`."""
    out = []
    for part in _TOKEN.split(text):
        if not part:
            continue
        props = []
        if part.startswith("**") and part.endswith("**"):
            part, b, i, va, mono = part[2:-2], True, False, None, False
        elif part.startswith("*") and part.endswith("*") and len(part) > 1:
            part, b, i, va, mono = part[1:-1], False, True, None, False
        elif part.startswith("^{"):
            part, b, i, va, mono = part[2:-1], False, False, "superscript", False
        elif part.startswith("_{"):
            part, b, i, va, mono = part[2:-1], False, False, "subscript", False
        elif part.startswith("`") and part.endswith("`"):
            part, b, i, va, mono = part[1:-1], False, False, None, True
        else:
            b, i, va, mono = False, False, None, False
        f = "Courier New" if mono else font
        if f:
            props.append(f'<w:rFonts w:ascii="{f}" w:hAnsi="{f}" w:cs="{f}"/>')
        if b or bold:
            props.append("<w:b/>")
        if i:
            props.append("<w:i/>")
        sz = size if not mono else (size or 28) - 2
        if sz:
            props.append(f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>')
        if va:
            props.append(f'<w:vertAlign w:val="{va}"/>')
        rpr = f"<w:rPr>{''.join(props)}</w:rPr>" if props else ""
        pieces = part.split("\t")
        body = '<w:tab/>'.join(f'<w:t xml:space="preserve">{escape(x)}</w:t>' for x in pieces)
        out.append(f"<w:r>{rpr}{body}</w:r>")
    return "".join(out)


def para(content: str, style: str | None = None, ppr: str = "") -> str:
    st = f'<w:pStyle w:val="{style}"/>' if style else ""
    return f"<w:p><w:pPr>{st}{ppr}</w:pPr>{content}</w:p>"


# ---------------------------------------------------------------- документ
class Doc:
    def __init__(self) -> None:
        self.body: list[str] = []
        self.media: list[tuple[str, Path]] = []
        self.sections: list[str] = []

    # --- абзаци
    def p(self, text: str, style: str | None = None, ppr: str = "", **kw) -> None:
        self.body.append(para(runs(text, **kw), style, ppr))

    def raw(self, xml: str) -> None:
        self.body.append(xml)

    def center(self, text: str, bold=False, size=None, after=0, before=0, caps=False) -> None:
        t = text.upper() if caps else text
        self.body.append(para(runs(t, size=size, bold=bold), "Plain",
                              f'<w:spacing w:before="{before}" w:after="{after}"/><w:jc w:val="center"/>'))

    def empty(self, n: int = 1) -> None:
        for _ in range(n):
            self.body.append(para("", "Plain"))

    def page_break(self) -> None:
        self.body.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

    def image(self, path: Path, width_cm: float) -> None:
        w, h = png_size(path)
        cx = int(width_cm * EMU_PER_CM)
        cy = int(cx * h / w)
        rid = f"rIdImg{len(self.media) + 1}"
        self.media.append((rid, path))
        n = len(self.media)
        self.body.append(para(
            f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
            f'<wp:docPr id="{n}" name="Рисунок {n}"/><wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
            f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:pic>'
            f'<pic:nvPicPr><pic:cNvPr id="{n}" name="img{n}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
            f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:ln w="6350"><a:solidFill><a:srgbClr val="808080"/></a:solidFill></a:ln></pic:spPr>'
            f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>', "Figure"))

    def table(self, rows: list[list[str]], widths: list[float], header: bool = True, size: int = 24,
              align: list[str] | None = None) -> None:
        total = sum(widths)
        cols = [round(TEXT_W * w / total) for w in widths]
        grid = "".join(f'<w:gridCol w:w="{c}"/>' for c in cols)
        out = [f'<w:tbl><w:tblPr><w:tblW w:w="{sum(cols)}" w:type="dxa"/>'
               '<w:tblBorders>' + "".join(f'<w:{s} w:val="single" w:sz="6" w:space="0" w:color="000000"/>'
                                         for s in ("top", "left", "bottom", "right", "insideH", "insideV")) +
               '</w:tblBorders><w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="85" w:type="dxa"/><w:right w:w="85" w:type="dxa"/></w:tblCellMar>'
               f'</w:tblPr><w:tblGrid>{grid}</w:tblGrid>']
        for ri, row in enumerate(rows):
            is_head = header and ri == 0
            trpr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if is_head else "<w:trPr><w:cantSplit/></w:trPr>"
            cells = []
            for ci, text in enumerate(row):
                jc = "center" if is_head else (align[ci] if align else "left")
                paras = "".join(para(runs(line, size=size, bold=is_head), "TableText", f'<w:jc w:val="{jc}"/>')
                                for line in str(text).split("\n"))
                cells.append(f'<w:tc><w:tcPr><w:tcW w:w="{cols[ci]}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>{paras}</w:tc>')
            out.append(f"<w:tr>{trpr}{''.join(cells)}</w:tr>")
        out.append("</w:tbl>")
        self.body.append("".join(out))
        self.body.append(para("", "AfterTable"))

    def toc(self) -> None:
        self.body.append(
            '<w:p><w:pPr><w:pStyle w:val="Plain"/></w:pPr><w:r><w:fldChar w:fldCharType="begin" w:dirty="true"/></w:r>'
            '<w:r><w:instrText xml:space="preserve"> TOC \\o "1-3" \\h \\z \\u </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>Зміст буде оновлено у Word</w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p>')

    def section_break(self, header: bool) -> None:
        """Закриває поточний розділ документа. header – чи показувати номер сторінки."""
        self.body.append(f'<w:p><w:pPr>{sect_pr(header)}</w:pPr></w:p>')

    # --- збирання
    def save(self, path: Path, last_header: bool = True) -> None:
        body = "".join(self.body) + sect_pr(last_header)
        doc = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {NS}><w:body>{body}</w:body></w:document>')
        rels = ['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
                '<Relationship Id="rIdSettings" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>',
                '<Relationship Id="rIdHeader" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/header" Target="header1.xml"/>']
        for rid, p in self.media:
            rels.append(f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{rid}.png"/>')
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml", CONTENT_TYPES)
            z.writestr("_rels/.rels", ROOT_RELS)
            z.writestr("word/document.xml", doc)
            z.writestr("word/styles.xml", STYLES)
            z.writestr("word/settings.xml", SETTINGS)
            z.writestr("word/header1.xml", HEADER)
            z.writestr("word/_rels/document.xml.rels",
                       '<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                       + "".join(rels) + "</Relationships>")
            for rid, p in self.media:
                z.write(p, f"word/media/{rid}.png")


def sect_pr(header: bool) -> str:
    h = '<w:headerReference w:type="default" r:id="rIdHeader"/>' if header else ""
    return (f'<w:sectPr>{h}<w:type w:val="nextPage"/><w:pgSz w:w="{PAGE_W}" w:h="{PAGE_H}"/>'
            f'<w:pgMar w:top="{M_TOP}" w:right="{M_RIGHT}" w:bottom="{M_BOTTOM}" w:left="{M_LEFT}" w:header="567" w:footer="567" w:gutter="0"/>'
            '<w:cols w:space="708"/></w:sectPr>')


NS = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
      'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
      'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
      'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
      'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')

CONTENT_TYPES = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                 '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                 '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
                 '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
                 '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
                 '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>'
                 '<Override PartName="/word/header1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"/>'
                 '</Types>')
ROOT_RELS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
             '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
             '</Relationships>')
SETTINGS = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:settings xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            '<w:updateFields w:val="true"/><w:defaultTabStop w:val="709"/><w:characterSpacingControl w:val="doNotCompress"/>'
            '<w:compat><w:compatSetting w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"/></w:compat>'
            '</w:settings>')
HEADER = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:hdr {NS}>'
          '<w:p><w:pPr><w:pStyle w:val="Plain"/><w:jc w:val="right"/></w:pPr>'
          '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
          '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
          '</w:p></w:hdr>')


def _style(sid: str, name: str, ppr: str = "", rpr: str = "", based: str = "Normal", kind: str = "paragraph",
           extra: str = "") -> str:
    b = f'<w:basedOn w:val="{based}"/>' if based else ""
    return (f'<w:style w:type="{kind}" w:styleId="{sid}"><w:name w:val="{name}"/>{b}{extra}<w:qFormat/>'
            f'<w:pPr>{ppr}</w:pPr><w:rPr>{rpr}</w:rPr></w:style>')


_H = '<w:keepNext/><w:keepLines/><w:pageBreakBefore/>' + f'<w:spacing w:before="0" w:after="{LINE + 60}"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>'
STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
    '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:eastAsia="Times New Roman" w:cs="Times New Roman"/>'
    '<w:sz w:val="28"/><w:szCs w:val="28"/><w:lang w:val="uk-UA" w:eastAsia="uk-UA" w:bidi="ar-SA"/></w:rPr></w:rPrDefault>'
    f'<w:pPrDefault><w:pPr><w:widowControl/><w:spacing w:after="0" w:line="{LINE}" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
    + _style("Normal", "Normal", f'<w:ind w:firstLine="{INDENT}"/><w:jc w:val="both"/>', based="")
    + _style("Plain", "Plain", '<w:ind w:firstLine="0"/><w:jc w:val="left"/>')
    + _style("Heading1", "heading 1", _H + '<w:outlineLvl w:val="0"/>', '<w:b/><w:caps/>')
    + _style("HeadingNoToc", "Заголовок без змісту", _H, '<w:b/><w:caps/>')
    + _style("Heading2", "heading 2", f'<w:keepNext/><w:keepLines/><w:spacing w:before="{LINE}" w:after="{LINE}"/>'
             f'<w:ind w:firstLine="{INDENT}"/><w:jc w:val="left"/><w:outlineLvl w:val="1"/>', '<w:b/>')
    + _style("Heading3", "heading 3", f'<w:keepNext/><w:keepLines/><w:spacing w:before="{LINE // 2}" w:after="{LINE // 2}"/>'
             f'<w:ind w:firstLine="{INDENT}"/><w:jc w:val="left"/><w:outlineLvl w:val="2"/>', '<w:b/><w:i/>')
    + _style("Figure", "Рисунок", f'<w:keepNext/><w:spacing w:before="{LINE // 2}" w:after="120" w:line="240" w:lineRule="auto"/>'
             '<w:ind w:firstLine="0"/><w:jc w:val="center"/>')
    + _style("FigCaption", "Підпис рисунка", f'<w:spacing w:before="0" w:after="{LINE}"/><w:ind w:firstLine="0"/><w:jc w:val="center"/>')
    + _style("TabCaption", "Назва таблиці", f'<w:keepNext/><w:spacing w:before="{LINE // 2}" w:after="60"/><w:ind w:firstLine="0"/><w:jc w:val="left"/>')
    + _style("TableText", "Текст таблиці", '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>', '<w:sz w:val="24"/><w:szCs w:val="24"/>')
    + _style("AfterTable", "Після таблиці", '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/>', '<w:sz w:val="12"/>')
    + _style("Formula", "Формула", f'<w:tabs><w:tab w:val="center" w:pos="{TEXT_W // 2}"/><w:tab w:val="right" w:pos="{TEXT_W}"/></w:tabs>'
             f'<w:spacing w:before="{LINE // 2}" w:after="{LINE // 2}"/><w:ind w:firstLine="0"/><w:jc w:val="left"/>')
    + _style("Code", "Програмний код", '<w:spacing w:after="0" w:line="240" w:lineRule="auto"/><w:ind w:firstLine="0"/><w:jc w:val="left"/>',
             '<w:rFonts w:ascii="Courier New" w:hAnsi="Courier New" w:cs="Courier New"/><w:sz w:val="20"/><w:szCs w:val="20"/>')
    + _style("TOC1", "toc 1", f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{TEXT_W}"/></w:tabs><w:ind w:left="0" w:right="567" w:firstLine="0"/><w:jc w:val="left"/>')
    + _style("TOC2", "toc 2", f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{TEXT_W}"/></w:tabs><w:ind w:left="284" w:right="567" w:firstLine="0"/><w:jc w:val="left"/>')
    + _style("TOC3", "toc 3", f'<w:tabs><w:tab w:val="right" w:leader="dot" w:pos="{TEXT_W}"/></w:tabs><w:ind w:left="567" w:right="567" w:firstLine="0"/><w:jc w:val="left"/>')
    + '<w:style w:type="character" w:styleId="Hyperlink"><w:name w:val="Hyperlink"/><w:rPr></w:rPr></w:style>'
    + '</w:styles>'
)
