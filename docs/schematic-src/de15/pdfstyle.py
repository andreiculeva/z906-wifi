"""Builds Z906_Bluetooth_power_switch_schematic.pdf (A4 landscape)."""
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

FONT_DIR = '/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DV', FONT_DIR + 'DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('DVB', FONT_DIR + 'DejaVuSans-Bold.ttf'))
pdfmetrics.registerFont(TTFont('DVM', FONT_DIR + 'DejaVuSansMono.ttf'))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily('DV', normal='DV', bold='DVB', italic='DV', boldItalic='DVB')

PAGE = landscape(A4)
MARGIN = 14 * mm
W = PAGE[0] - 2 * MARGIN

INK = colors.HexColor('#1f2933')
MUTED = colors.HexColor('#52606d')
ACCENT = colors.HexColor('#1565c0')
RED = colors.HexColor('#c62828')
LIGHT = colors.HexColor('#eef2f6')
LINE = colors.HexColor('#cbd2d9')

H1 = ParagraphStyle('h1', fontName='DVB', fontSize=20, leading=24, textColor=INK, spaceAfter=2)
SUB = ParagraphStyle('sub', fontName='DV', fontSize=10.5, leading=14, textColor=MUTED, spaceAfter=8)
H2 = ParagraphStyle('h2', fontName='DVB', fontSize=13.5, leading=17, textColor=INK, spaceBefore=4, spaceAfter=5)
H3 = ParagraphStyle('h3', fontName='DVB', fontSize=10.5, leading=13, textColor=ACCENT, spaceBefore=2, spaceAfter=3)
BODY = ParagraphStyle('body', fontName='DV', fontSize=9.2, leading=12.6, textColor=INK, alignment=TA_LEFT)
SMALL = ParagraphStyle('small', parent=BODY, fontSize=8.2, leading=10.8, textColor=MUTED)
CELL = ParagraphStyle('cell', parent=BODY, fontSize=8.4, leading=10.8)
CELLB = ParagraphStyle('cellb', parent=CELL, fontName='DVB')
HEAD = ParagraphStyle('head', parent=CELL, fontName='DVB', textColor=colors.white)


def img(path, width):
    w, h = PILImage.open(path).size
    return Image(path, width=width, height=width * h / w)


def table(rows, widths, header=True, zebra=True):
    data = []
    for i, r in enumerate(rows):
        style = HEAD if (header and i == 0) else CELL
        data.append([c if not isinstance(c, str) else Paragraph(c, style) for c in r])
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    st = [
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LINEBELOW', (0, 0), (-1, -1), 0.4, LINE),
        ('TOPPADDING', (0, 0), (-1, -1), 3.2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3.2),
        ('LEFTPADDING', (0, 0), (-1, -1), 5),
        ('RIGHTPADDING', (0, 0), (-1, -1), 5),
    ]
    if header:
        st.append(('BACKGROUND', (0, 0), (-1, 0), INK))
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                st.append(('BACKGROUND', (0, i), (-1, i), LIGHT))
    t.setStyle(TableStyle(st))
    return t


def note_box(title, paras, width, color=ACCENT, bg=colors.HexColor('#f1f6fd')):
    inner = [Paragraph(title, ParagraphStyle('nb', parent=H3, textColor=color))] + \
            [Paragraph(p, BODY) for p in paras]
    t = Table([[inner]], colWidths=[width])
    t.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), bg),
        ('LINEBEFORE', (0, 0), (0, -1), 3, color),
        ('LEFTPADDING', (0, 0), (-1, -1), 9), ('RIGHTPADDING', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 6), ('BOTTOMPADDING', (0, 0), (-1, -1), 7),
    ]))
    return t


