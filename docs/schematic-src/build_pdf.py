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


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('DV', 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 8 * mm, 'Z906 Wi-Fi bridge · Bluetooth receiver power switch · rev. 1.1 · 7 Dec 2026')
    canvas.drawRightString(PAGE[0] - MARGIN, 8 * mm, f'Sheet {doc.page} of 4')
    canvas.setStrokeColor(LINE)
    canvas.line(MARGIN, 11 * mm, PAGE[0] - MARGIN, 11 * mm)
    canvas.restoreState()


def build(out):
    doc = SimpleDocTemplate(out, pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=12 * mm, bottomMargin=15 * mm,
                            title='Z906 bridge – Bluetooth receiver power switch',
                            author='Z906 Wi-Fi bridge project',
                            subject='Electrical schematic and wiring')
    s = []

    # ---------------------------------------------------------------- Sheet 1
    s.append(Paragraph('Bluetooth receiver power switch', H1))
    s.append(Paragraph('Electrical scheme for the Z906 Wi-Fi bridge (M5Stack Atom Lite). '
                       'The ESP32 switches the 5 V supply of one or two USB-powered Bluetooth receivers, '
                       'so a receiver only runs while its Z906 input is selected.', SUB))
    s.append(Paragraph('Sheet 1 — System overview', H2))
    s.append(img('overview.png', W * 0.8))
    s.append(Spacer(1, 6))
    col = (W - 12) / 3
    s.append(Table([[
        note_box('How it works', [
            'One 5 V USB charger powers the ESP32. The ESP32\'s Grove port (5V, GND, G26, G32) carries that supply and the control signals to the switch board.',
            'When the receiver\'s input is selected (from the console, the remote or the app), the ESP32 drives G26 high '
            'and Q1 connects 5 V to the receiver.'], col),
        note_box('Power budget', [
            'ESP32 with Wi-Fi: up to ~250 mA. Bluetooth receiver: 100–300 mA each. Switch circuit: ~3 mA.',
            '<b>Total with two receivers: under 0.9 A.</b> A 2 A charger leaves ample margin. '
            'Keep the load on the ESP32\'s Grove 5V pin below ~0.5 A per receiver.'], col),
        note_box('Grounding', [
            'All grounds are common: charger −, ESP32 GND, switch board, USB breakouts, and (through DE-15 pin 6) the Z906.',
            'An isolated phone charger avoids ground loops. Don\'t power this from a PC USB port.'], col,
            color=RED, bg=colors.HexColor('#fdf3f3')),
    ]], colWidths=[col + 4] * 3, style=[('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                                         ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    s.append(PageBreak())

    # ---------------------------------------------------------------- Sheet 2
    s.append(Paragraph('Sheet 2 — Schematic, channel 1 (G26)', H2))
    s.append(img('schematic.png', W))
    s.append(Spacer(1, 4))
    col2 = (W - 8) / 2
    s.append(Table([[
        note_box('Operation', [
            '<b>G26 low (or ESP32 off / booting):</b> R3 holds Q2 off. R1 pulls Q1\'s gate to +5 V, '
            'so V<sub>GS</sub> = 0 V and Q1 is off. The receiver gets 0 V.',
            '<b>G26 high (3.3 V):</b> about 2.6 mA flows into Q2\'s base through R2. Q2 saturates and pulls the gate to ≈ 0.1 V. '
            'With V<sub>GS</sub> ≈ −4.9 V, Q1 is fully on (≈ 50 mΩ), and the receiver gets ≈ 4.98 V.'], col2),
        note_box('Design notes', [
            '• <b>High-side switching:</b> the receiver\'s ground also connects to the Z906 through the audio cable, '
            'so switching the ground would not turn it off cleanly and can cause hum. Only +5 V is switched.',
            '• <b>C1:</b> place it close to where the Grove 5V/GND wires reach the board. It covers the receiver\'s switch-on current '
            'surge, which could otherwise reset the ESP32.',
            '• Q1 must be a <b>logic-level</b> P-MOSFET (rated at V<sub>GS</sub> = −4.5 V). Do not use IRF9540, IRF4905 or FQP27P06.'],
            col2),
    ]], colWidths=[col2 + 4] * 2, style=[('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                                          ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    s.append(PageBreak())

    # ---------------------------------------------------------------- Sheet 3
    s.append(Paragraph('Sheet 3 — Connections (netlist) and parts list', H2))
    net_rows = [
        ['Net', 'Connects', 'Wire colour', 'Notes'],
        ['<b>+5V</b>', 'ESP32 Grove <b>5V</b> · C1 (+) · R1 pin 1 · Q1 <b>S</b>', 'red', 'Supply from the charger, through the ESP32'],
        ['<b>GND</b>', 'ESP32 Grove <b>GND</b> · C1 (−) · R3 pin 2 · Q2 <b>E</b> · J1 <b>GND</b>', 'black',
         'Common ground, also tied to the Z906 via DE-15 pin 6'],
        ['<b>CTRL1</b>', 'ESP32 Grove <b>G26</b> · R2 pin 1', 'yellow', '3.3 V logic from the ESP32'],
        ['<b>BASE1</b>', 'R2 pin 2 · R3 pin 1 · Q2 <b>B</b>', '—', 'On the board'],
        ['<b>GATE1</b>', 'R1 pin 2 · Q2 <b>C</b> · Q1 <b>G</b>', '—', 'On the board'],
        ['<b>+5V_BT1</b>', 'Q1 <b>D</b> · J1 <b>VBUS</b>', 'red', 'Switched supply to receiver 1'],
        ['—', 'J1 <b>D−</b>, <b>D+</b>', '—', 'Not connected (power only)'],
    ]
    s.append(table(net_rows, [26 * mm, 105 * mm, 26 * mm, W - 157 * mm]))
    s.append(Spacer(1, 3))
    s.append(Paragraph('<b>Channel 2 (optional):</b> repeat CTRL, BASE, GATE and +5V_BT with ESP32 <b>G32</b>, '
                       'Q1′, Q2′, R1′–R3′ and J2. +5V, GND and C1 are shared.', SMALL))
    s.append(Spacer(1, 8))
    bom = [
        ['Ref', 'Qty*', 'Part', 'Value / type', 'Examples / notes'],
        ['Q1', '1', 'P-channel MOSFET, logic level', '−20 to −30 V, ≥ 2 A, R<sub>DS(on)</sub> specified at V<sub>GS</sub> = −4.5 V',
         '<b>AO3401A</b> (SOT-23, on a SOT-23→DIP adapter) or <b>NDP6020P</b> (TO-220)'],
        ['Q2', '1', 'NPN transistor', 'small-signal, TO-92', '<b>BC547</b> or <b>2N3904</b> (pin order differs, see sheet 4)'],
        ['R1', '1', 'Resistor', '10 kΩ, ¼ W', 'Gate pull-up: keeps Q1 off by default'],
        ['R2', '1', 'Resistor', '1 kΩ, ¼ W', 'Base resistor'],
        ['R3', '1', 'Resistor', '10 kΩ, ¼ W', 'Base pull-down: keeps the receiver off while the ESP32 boots'],
        ['C1', '1 (shared)', 'Electrolytic capacitor', '470 µF, ≥ 10 V', 'Mind the polarity'],
        ['J1', '1', 'USB-A female breakout', 'with screw terminals or pads', 'The receiver plugs in with its own cable'],
        ['—', '1', 'USB charger', '5 V, ≥ 2 A, isolated', 'Branded (Anker, Samsung, Apple…)'],
        ['—', '1', 'Grove (HY2.0-4P) to 2.54 mm jumper cable', 'M5Stack Grove2Dupont or similar', 'Connects the ESP32\'s Grove port (G26, G32, 5V, GND)'],
        ['—', '1', 'Perfboard + wire', 'about 5 × 7 cm; 0.25–0.5 mm² wire', 'Red = +5V, black = GND, yellow = G26, orange = G32'],
    ]
    s.append(table(bom, [14 * mm, 18 * mm, 52 * mm, 72 * mm, W - 156 * mm]))
    s.append(Spacer(1, 3))
    s.append(Paragraph('* Per receiver. For two receivers, double everything except C1, the charger and the perfboard.', SMALL))
    s.append(PageBreak())

    # ---------------------------------------------------------------- Sheet 4
    s.append(Paragraph('Sheet 4 — Component pin-outs, assembly and test', H2))
    s.append(img('pinouts.png', W * 0.92))
    s.append(Paragraph('TO-92 parts are drawn with the <b>flat face toward you</b> and the leads pointing down. '
                       'Always confirm against the datasheet of the exact part you bought.', SMALL))
    s.append(Spacer(1, 6))
    col3 = (W - 12) / 3
    assembly = note_box('Assembly', [
        '1. Fit R1, R2, R3, Q2 and Q1 on the perfboard, following sheet 2.',
        '2. Fit C1 near the wires to the ESP32\'s <b>5V</b> and <b>GND</b> pins, with + to 5V.',
        '3. Connect the board to the ESP32\'s <b>Grove port</b> with a Grove-to-jumper cable: <b>5V</b> (red), <b>GND</b> (black), <b>G26</b>. '
        'Check the Grove pin labels printed on the ESP32; wire colours vary between cables.',
        '4. Wire Q1 D → J1 VBUS and GND → J1 GND. Leave D− and D+ unconnected.',
        '5. Connect the receiver\'s audio output to the chosen Z906 input.'], col3)
    test = note_box('Test before connecting the receiver', [
        '1. Power only the ESP32 and the board. Measure J1 VBUS to GND: it should read <b>0 V</b>.',
        '2. Temporarily connect R2\'s input (the G26 wire) to the ESP32\'s <b>3V3</b> pin. '
        'VBUS should read about <b>4.9–5.0 V</b>, and Q1 G about <b>0.1 V</b>.',
        '3. Remove the jumper: VBUS should drop back to 0 V.',
        '4. Plug in the receiver and switch it on through the app: the ESP32 must not restart. '
        'If it does, check C1 and the charger.'], col3, color=colors.HexColor('#2e7d32'),
        bg=colors.HexColor('#f1f8f2'))
    trouble = note_box('Troubleshooting', [
        '• <b>Always on:</b> R1 missing, Q1 wired with D and S swapped (its internal diode then conducts), or a non-logic-level MOSFET.',
        '• <b>Never on:</b> Q2 inserted backwards (BC547 vs 2N3904 pin order), R2 or R3 swapped, or G26 not reaching R2.',
        '• <b>Hum:</b> check the charger, and that the receiver isn\'t also powered from elsewhere.',
        '• <b>Firmware:</b> bridge firmware 1.1 does not drive G26/G32 yet, so the receiver stays off. '
        'Receiver control (input → G26/G32) arrives with firmware 1.2.'], col3, color=RED,
        bg=colors.HexColor('#fdf3f3'))
    s.append(Table([[assembly, test, trouble]], colWidths=[col3 + 4] * 3,
                   style=[('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                          ('VALIGN', (0, 0), (-1, -1), 'TOP')]))

    doc.build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == '__main__':
    build('Z906_Bluetooth_power_switch_schematic.pdf')
