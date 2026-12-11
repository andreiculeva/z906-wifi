"""Builds Z906_DE15_adapter_wiring.pdf (A4 landscape, 5 sheets)."""
from pdfstyle import *  # noqa: F401,F403  (fonts, styles, img, table, note_box)
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

GREEN = colors.HexColor('#2e7d32')
SHEETS = 5


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('DV', 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 8 * mm, 'Z906 Wi-Fi bridge · DE-15 adapter wiring (console ↔ ESP32 ↔ subwoofer) · rev. 1.1 · 7 Dec 2026')
    canvas.drawRightString(PAGE[0] - MARGIN, 8 * mm, f'Sheet {doc.page} of {SHEETS}')
    canvas.setStrokeColor(LINE)
    canvas.line(MARGIN, 11 * mm, PAGE[0] - MARGIN, 11 * mm)
    canvas.restoreState()


def row3(boxes):
    n = len(boxes)
    w = (W - 4 * (n - 1)) / n
    return Table([boxes], colWidths=[w + 4] * n,
                 style=[('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), 4),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP')]), w


def build(out):
    doc = SimpleDocTemplate(out, pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=12 * mm, bottomMargin=15 * mm,
                            title='Z906 bridge – DE-15 adapter wiring', author='Z906 Wi-Fi bridge project',
                            subject='Wiring between the Z906 console, the DE-15 breakouts and the ESP32')
    s = []
    col3 = (W - 8) / 3

    # ------------------------------------------------------------ Sheet 1
    s.append(Paragraph('DE-15 adapter wiring', H1))
    s.append(Paragraph('How the Z906 console cable, the two DE-15 breakouts and the M5Stack Atom Lite are wired. '
                       'The adapter sits between the subwoofer\'s console port and the console cable. '
                       'Most pins pass straight through; the ESP32 intercepts only the serial link (pins 12, 13) and the '
                       'power-on signal (pin 15).', SUB))
    s.append(Paragraph('Sheet 1 — Overview', H2))
    s.append(img('overview.png', W * 0.97))
    s.append(Spacer(1, 6))
    t, _ = row3([
        note_box('What goes where', [
            '<b>Male DE-15</b>: plugs into the subwoofer\'s console socket.',
            '<b>Female DE-15</b>: the console\'s cable plugs into it, exactly as it plugged into the subwoofer before.',
            '<b>Pins 1–11</b>: wired straight between the two breakouts. <b>Pins 12, 13, 15</b>: each breakout goes to its '
            'own ESP32 pin. <b>Pin 14</b>: not connected.'], col3),
        note_box('Never', [
            '• Connect <b>pin 11</b> (the amp\'s 3.3 V supply) to the ESP32. It only passes through to the console.',
            '• Tie <b>pin 15</b> to GND. The amp would then keep its amplifiers powered all the time and heat up.',
            '• Connect the male and female pins 12, 13 or 15 to each other.'], col3,
            color=RED, bg=colors.HexColor('#fdf3f3')),
        note_box('Power and fallback', [
            'The ESP32 runs from a 5 V USB-C phone charger and must stay powered: while it\'s off, the console '
            'can\'t talk to the amp.',
            'To go back to stock at any time, unplug the adapter and plug the console cable straight into the subwoofer.'],
            col3, color=GREEN, bg=colors.HexColor('#f1f8f2')),
    ])
    s.append(t)
    s.append(PageBreak())

    # ------------------------------------------------------------ Sheet 2
    s.append(Paragraph('Sheet 2 — Wiring diagram', H2))
    s.append(img('wiring.png', W * 0.92))
    s.append(Paragraph('Pin functions are from the published Z906 interface documentation (nomis/logitech-z906). '
                       'Arrows show the direction of each signal. The serial link is 3.3 V TTL, 57600 baud, 8O1, so '
                       'the ESP32 connects directly with no level shifter.', SMALL))
    s.append(PageBreak())

    # ------------------------------------------------------------ Sheet 3
    s.append(Paragraph('Sheet 3 — Connector faces and pin functions', H2))
    s.append(img('faces.png', W * 0.86))
    s.append(Paragraph('The female face is the mirror image of the male. On screw-terminal breakouts, go by the pin '
                       'numbers printed on the board, not by position.', SMALL))
    s.append(Spacer(1, 5))
    pins = [
        ['Pin', 'Amplifier side', 'Console side', 'In this adapter'],
        ['1, 2', 'Headphones R, L', '—', 'Straight through'],
        ['3', 'Audio ground', 'Audio ground', 'Straight through'],
        ['4, 5', '—', 'Aux R, L (console\'s 3.5 mm input)', 'Straight through'],
        ['6', 'Ground', 'Ground', 'Straight through + <b>ESP32 GND</b>'],
        ['7', 'Unknown (not required)', 'Unknown (not required)', 'Straight through; recommended, keeps pin 8 timing as stock'],
        ['10', 'Unused', 'Unknown (not required)', 'Optional: may be left unconnected'],
        ['8', 'Outputs 3.3 V briefly at power-up/comms start', 'Pull-up; amplifier presence', 'Straight through'],
        ['9', 'Unused', '3.3 V out when powered (not required)', 'Straight through (may be missing in VGA cables)'],
        ['11', '3.3 V supply', 'Power supply input', 'Straight through. <b>Never to the ESP32.</b>'],
        ['12', '<b>TX</b>', '<b>RX</b>', 'Male 12 → ESP32 <b>G33</b> · ESP32 <b>G19</b> → female 12'],
        ['13', '<b>RX</b>', '<b>TX</b>', 'ESP32 <b>G23</b> → male 13 · female 13 → ESP32 <b>G22</b>'],
        ['14', 'Unused', 'Unused', 'Not connected'],
        ['15', 'Pull-up; "console present" (low = power the speakers)', 'Pulls to 0 V while on',
         'Female 15 → ESP32 <b>G21</b> · ESP32 <b>G25</b> → male 15'],
    ]
    s.append(table(pins, [16 * mm, 72 * mm, 68 * mm, W - 156 * mm]))
    s.append(PageBreak())

    # ------------------------------------------------------------ Sheet 4
    s.append(Paragraph('Sheet 4 — Wire list and parts', H2))
    wires = [
        ['Wire', 'From', 'To', 'Colour', 'Note'],
        ['W1–W2', 'Male 1, 2', 'Female 1, 2', 'blue / white', 'Headphone audio'],
        ['W3', 'Male 3', 'Female 3', 'black', 'Audio ground'],
        ['W4–W5', 'Male 4, 5', 'Female 4, 5', 'blue / white', 'Aux audio from the console'],
        ['W6', 'Male 6', 'Female 6', 'black', 'Ground'],
        ['W7–W10', 'Male 7, 8, 9, 10', 'Female 7, 8, 9, 10', 'grey / purple (8)', 'One wire each; W10 (pin 10) is optional'],
        ['W11', 'Male 11', 'Female 11', 'red', '3.3 V to the console'],
        ['W12', 'Male 12', 'ESP32 <b>G33</b> (header)', 'orange', 'Amp → ESP32 serial'],
        ['W13', 'ESP32 <b>G23</b> (header)', 'Male 13', 'yellow', 'ESP32 → amp serial'],
        ['W14', 'ESP32 <b>G25</b> (header)', 'Male 15', 'green', 'Power-on signal to the amp'],
        ['W15', 'ESP32 <b>G19</b> (header)', 'Female 12', 'orange', 'ESP32 → console serial'],
        ['W16', 'Female 13', 'ESP32 <b>G22</b> (header)', 'yellow', 'Console → ESP32 serial'],
        ['W17', 'Female 15', 'ESP32 <b>G21</b> (header)', 'green', 'Console "on" signal'],
        ['W18', 'Male 6', 'ESP32 <b>GND</b> (header)', 'black', 'Second wire in the pin-6 terminal'],
        ['W19', 'Male shell terminal (GND)', 'Female shell terminal (GND)', 'black', 'Cable shield, as in the original cable'],
    ]
    s.append(table(wires, [20 * mm, 52 * mm, 58 * mm, 32 * mm, W - 162 * mm]))
    s.append(Paragraph('Pin 14 is not connected; pin 10 may be left out (unused on the amplifier side). '
                       'The adapter uses only the ESP32\'s 2.54 mm header; its 5V and 3V3 pins stay unused. '
                       'The Grove port (G26, G32, 5V, GND) is left free for the Bluetooth switch board. '
                       '<b>Optional protection:</b> a 1 kΩ resistor in series with each serial wire '
                       '(W12, W13, W15, W16), near the ESP32. It limits current if a wire is misplaced or the ESP32 is '
                       'unpowered while the subwoofer is on.', SMALL))
    s.append(Spacer(1, 6))
    parts = [
        ['Qty', 'Part', 'Notes'],
        ['1', 'DE-15 (VGA) <b>male</b> breakout with screw terminals', 'Search "VGA male breakout terminal board"'],
        ['1', 'DE-15 (VGA) <b>female</b> breakout with screw terminals', 'Search "VGA female breakout terminal board"'],
        ['1', 'M5Stack Atom Lite', 'With the z906_esp32 firmware (repository, firmware/bin)'],
        ['7', '2.54 mm female jumper wires', 'For G19, G21, G22, G23, G25, G33 and GND on the ESP32 header'],
        ['~2 m', 'Hook-up wire, 0.14–0.25 mm² (AWG 26–24), several colours', 'Bootlace ferrules help in screw terminals'],
        ['1', '5 V / ≥ 2 A USB charger + USB-C cable', 'Isolated, branded; shared with the Bluetooth switch board'],
        ['opt.', '4 × 1 kΩ resistors, small enclosure', 'Protection resistors (see above); a box for the two breakouts and the ESP32'],
    ]
    s.append(table(parts, [16 * mm, 120 * mm, W - 136 * mm]))
    s.append(PageBreak())

    # ------------------------------------------------------------ Sheet 5
    s.append(Paragraph('Sheet 5 — Assembly, checks and first power-up', H2))
    checks = [
        ['Continuity check (multimeter beep mode, nothing plugged in, ESP32 disconnected)', 'Expected'],
        ['Male pin <i>n</i> ↔ female pin <i>n</i>, for n = 1 … 11 (skip 10 if not wired) · male shell ↔ female shell', 'beep (each one)'],
        ['Male 12 ↔ female 12 · male 13 ↔ female 13 · male 15 ↔ female 15 · male 14 ↔ female 14', '<b>no</b> beep'],
        ['Pin 11 ↔ pin 6 (on both breakouts) · each pin ↔ its neighbours', '<b>no</b> beep'],
        ['Then connect the ESP32: male 12 ↔ G33 · male 13 ↔ G23 · male 15 ↔ G25 · female 12 ↔ G19 · female 13 ↔ G22 · '
         'female 15 ↔ G21 · male 6 ↔ GND', 'beep (each one)'],
    ]
    s.append(table(checks, [W - 40 * mm, 40 * mm]))
    s.append(Spacer(1, 6))
    t, _ = row3([
        note_box('First power-up', [
            '1. Flash the ESP32 and set up Wi-Fi with nothing else connected.',
            '2. Plug the <b>male</b> side into the subwoofer, but don\'t connect the console yet. Within a few seconds the '
            'app should show "Connected". Switch on from the app: the speakers play.',
            '3. Switch off from the app, then plug the console cable into the <b>female</b> side. Press the console\'s '
            'power button: it lights up as usual, and volume changes show in the app.',
            '4. Optional check: with the subwoofer on, female pin 11 to pin 6 reads ≈ 3.3 V. Male pin 15 to pin 6 '
            'reads ≈ 3.3 V with the speakers off and ≈ 0 V with them on.'], col3, color=GREEN,
            bg=colors.HexColor('#f1f8f2')),
        note_box('Troubleshooting', [
            '• <b>App: "amplifier not answering"</b> (LED blinks red): male 12/13 are swapped, G33/G23 are swapped, '
            'or W18 (GND) is missing.',
            '• <b>Console shows 3 input LEDs (error)</b>: no serial reply. Check W15/W16 (female 12/13 ↔ G19/G22), '
            'and that the ESP32 is powered.',
            '• <b>Console shows 2 input LEDs</b>: pin 8 isn\'t passing through (W8).',
            '• <b>Console works, speakers stay silent</b>: check the pin 15 path (W17 → G21, G25 → W14).',
            '• <b>Hum</b>: check W3/W6 and the charger.'], col3, color=RED, bg=colors.HexColor('#fdf3f3')),
        note_box('Using cut VGA cables instead of breakouts', [
            'Cut a male-to-female VGA <b>extension</b> cable: the male end goes to the subwoofer and the female end takes the console cable.',
            'Match every wire to its pin with the multimeter; the colours aren\'t standard. Pins 1–3 are coax cores. '
            'Many cheap cables leave out pins 9, 11, 12 or 15, so pick a fully wired one.',
            '<b>Important:</b> VGA cables often join pins 5, 6, 7, 8 and 10 together as grounds. Check that no two pins '
            'beep to each other. If they do, that cable would short the console\'s audio and pin 8, so don\'t use it.'],
            col3),
    ])
    s.append(t)

    doc.build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == '__main__':
    build('Z906_DE15_adapter_wiring.pdf')
