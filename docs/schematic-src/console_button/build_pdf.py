"""Builds Z906_console_power_button_wiring.pdf (A4 landscape, 3 sheets)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'de15'))
from pdfstyle import *  # noqa: F401,F403
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table

GREEN = colors.HexColor('#2e7d32')
AMBER = colors.HexColor('#b26a00')
SHEETS = 3


def footer(canvas, doc):
    canvas.saveState()
    canvas.setFont('DV', 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN, 8 * mm, 'Z906 Wi-Fi bridge · console power button (ESP32 G32 → PC817) · rev. 1.0 · 8 Dec 2026')
    canvas.drawRightString(PAGE[0] - MARGIN, 8 * mm, f'Sheet {doc.page} of {SHEETS}')
    canvas.setStrokeColor(LINE)
    canvas.line(MARGIN, 11 * mm, PAGE[0] - MARGIN, 11 * mm)
    canvas.restoreState()


def cols(boxes, gap=4):
    n = len(boxes)
    w = (W - gap * (n - 1)) / n
    return Table([boxes], colWidths=[w + gap] * (n - 1) + [w],
                 style=[('LEFTPADDING', (0, 0), (-1, -1), 0), ('RIGHTPADDING', (0, 0), (-1, -1), gap),
                        ('VALIGN', (0, 0), (-1, -1), 'TOP')]), w


def build(out):
    doc = SimpleDocTemplate(out, pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=11 * mm, bottomMargin=15 * mm,
                            title='Z906 console power button wiring', author='Z906 Wi-Fi bridge')
    s = []
    here = os.path.dirname(os.path.abspath(__file__))

    # ---------------- Sheet 1: schematic
    s.append(Paragraph('Console power button: ESP32 presses it through an optocoupler', H1))
    s.append(Paragraph('Lets the app switch the console (and with it the speakers) on and off exactly like its own '
                       'power button. No IR, no change to the serial wiring. One signal travels down the existing '
                       'console cable on the unused pin 14.', SUB))
    s.append(img(os.path.join(here, 'console_button_schematic.png'), W))
    s.append(Spacer(1, 5))
    w3 = (W - 8) / 3
    t, w3 = cols([
        note_box('How it works', [
            'G32 goes high for 0.3 s → about 6 mA flows through R1 and the PC817\'s LED.',
            'The LED switches on the PC817\'s transistor, which connects pad A to pad B: the console sees a normal '
            'press of its power button.',
            'The ESP32 already sees whether the console is on (pin 15), so it presses only when needed and checks '
            'the result. It never toggles the wrong way.'], w3),
        note_box('Two checks before soldering (sheet 2)', [
            '<b>1.</b> Does the console cable have a wire on pin 14? If not, run one thin extra wire instead.',
            '<b>2.</b> Which button pad is ≈ 3.3 V (A) and which is 0 V (B)? The PC817 only switches one way '
            'round. If neither pad is at 0 V, use a PhotoMOS relay instead (sheet 3).'], w3, color=AMBER,
            bg=colors.HexColor('#fff7e6')),
        note_box('Safety', [
            'Switch the subwoofer off at its rear switch and unplug its mains cable before opening the console '
            'or soldering. Unplug the console cable from the adapter while you work on it.',
            'Everything here is 3.3 V and the console\'s own ground; nothing touches mains.'], w3, color=RED,
            bg=colors.HexColor('#fdecea')),
    ])
    s.append(t)
    s.append(PageBreak())

    # ---------------- Sheet 2: parts, checks, wiring
    s.append(Paragraph('Parts, checks and step-by-step wiring', H1))
    s.append(Spacer(1, 3))
    bom = [
        ['Ref', 'Part', 'Value / type', 'Notes'],
        ['U1', 'Optocoupler', '<b>PC817</b> (PC817C or any PC817 / EL817 / LTV-817 / FOD817), DIP-4',
         'Through-hole is easiest to hand-solder. Sold in packs of 10–50 for a few euros.'],
        ['R1', 'Resistor', '<b>330 Ω</b>, ¼ W', '220–470 Ω all work. Sits in the adapter, between ESP32 G32 and female pin 14.'],
        ['—', 'Wire', 'Thin insulated wire, ~0.14–0.25 mm² (AWG 24–26)', '3 short pieces inside the console; '
         'one extra ~3 m piece only if the cable has no pin 14 wire.'],
        ['—', 'Insulation', 'Heat-shrink, Kapton tape or a dab of hot glue',
         'Insulate the PC817 legs and fix it so it can\'t touch other parts.'],
        ['—', 'Tools', 'Soldering iron, multimeter, small screwdriver', ''],
    ]
    s.append(table(bom, [12 * mm, 26 * mm, 95 * mm, W - 133 * mm]))
    s.append(Spacer(1, 6))

    left_w = W * 0.62
    steps = [
        ['#', 'Step'],
        ['1', '<b>Check the pin 14 wire.</b> Open the console. Find where its cable enters the board. With the cable '
              'unplugged from the adapter, put the multimeter in continuity mode: one probe on <b>pin 14</b> of the '
              'cable\'s male plug, the other on each wire/pad where the cable lands on the console board. '
              'A beep = that pad is pin 14\'s wire: use it. No beep anywhere = no wire: see sheet 3, "no pin 14 wire".'],
        ['2', '<b>Find pads A and B.</b> Close the console loosely, plug its cable back into the adapter and switch '
              'the subwoofer on (console can stay in standby). Multimeter on DC volts, black probe on console ground '
              '(the DE-15 plug\'s metal shell, or pin 6). Touch the red probe to each leg of the power button '
              '(4 legs = 2 internally joined pairs). The pair at <b>≈ 3.3 V is pad A</b>, the pair at <b>0 V is pad B</b>. '
              'Mark them. Switch off and unplug again.'],
        ['3', '<b>Solder U1.</b> Bend the legs and solder short wires: <b>pin 4 (collector) → pad A</b>, '
              '<b>pin 3 (emitter) → pad B</b>, <b>pin 2 (cathode) → console GND</b> (pad B is fine if it reads '
              '0 V, or the cable\'s pin 6 wire), <b>pin 1 (anode) → the pin 14 wire</b> found in step 1. '
              'Solder to the button legs on the underside of the board, or to nearby pads on the same track.'],
        ['4', '<b>Insulate and fix U1</b> (heat-shrink each leg or Kapton tape, then hot glue) where it doesn\'t touch '
              'anything and doesn\'t block the button. Close the console.'],
        ['5', '<b>Adapter side.</b> Solder <b>R1 (330 Ω)</b> between ESP32 <b>G32</b> (Grove port) and the '
              '<b>female</b> breakout\'s <b>pin 14</b>. Leave the <b>male</b> (subwoofer) side pin 14 '
              '<b>unconnected</b>.'],
        ['6', '<b>Test</b> as on sheet 3 before relying on it.'],
    ]
    st = table(steps, [8 * mm, left_w - 8 * mm])
    right = [img(os.path.join(here, 'pc817_pinout.png'), W - left_w - 6),
             Spacer(1, 6),
             note_box('Pin 14 on the adapter', [
                 'Your adapter wiring (rev. 1.1) leaves pin 14 unconnected on both breakouts, so it\'s free: only '
                 'the <b>female</b> (console) side is used. Don\'t link female 14 to male 14.'],
                 W - left_w - 6, color=GREEN, bg=colors.HexColor('#edf7ee'))]
    s.append(Table([[st, right]], colWidths=[left_w + 6, W - left_w - 6],
                   style=[('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 0),
                          ('RIGHTPADDING', (0, 0), (0, 0), 6)]))
    s.append(PageBreak())

    # ---------------- Sheet 3: test, troubleshooting, alternatives
    s.append(Paragraph('Testing, troubleshooting and alternatives', H1))
    s.append(Spacer(1, 3))
    tests = [
        ['Test', 'How', 'Expected'],
        ['1. Button still works', 'Everything plugged in, subwoofer on. Press the console\'s power button normally.',
         'Console turns on and off as before. If not: U1 output is reversed or shorted (check pads A/B).'],
        ['2. Manual press (no firmware needed)', 'At the adapter, briefly (½ s) touch the <b>G32 end of R1</b> to '
         '<b>pin 11 (3.3 V)</b> with a wire. Disconnect R1 from G32 for this test or leave the ESP32 unplugged.',
         'Console toggles on/off each touch, exactly like pressing the button.'],
        ['3. From the app', 'Reconnect R1 to G32. With firmware 1.3.2, use power on/off in the app.',
         'Console and speakers switch together in about 1 s. Status shows the real state.'],
    ]
    s.append(table(tests, [44 * mm, 110 * mm, W - 154 * mm]))
    s.append(Spacer(1, 6))
    trouble = [
        ['Symptom', 'Cause / fix'],
        ['Test 2 does nothing', 'No current through the LED: check pin 1 vs pin 2 orientation (dot = pin 1), the pin 14 '
         'wire continuity, and that pin 2 goes to console ground.'],
        ['Console turns on by itself / button acts "stuck"', 'U1 output connected to the wrong pads or C-E reversed: '
         'pin 4 must be on the ≈ 3.3 V pad (A), pin 3 on the 0 V pad (B).'],
        ['Button stops working after soldering', 'Solder bridge or a pad lifted. Check pads A and B aren\'t shorted '
         '(continuity mode, console unplugged): they should only beep while the button is pressed.'],
        ['Works only sometimes', 'Press too short: firmware holds it 0.3 s; if needed it can be lengthened.'],
    ]
    s.append(table(trouble, [58 * mm, W - 58 * mm]))
    s.append(Spacer(1, 6))
    w2 = (W - 4) / 2
    t, _ = cols([
        note_box('If the cable has no pin 14 wire', [
            'Run <b>one</b> thin insulated wire from U1 pin 1 inside the console, out next to the console cable '
            '(through the cable\'s strain relief or a small notch), to <b>R1</b> at the adapter. Ground already '
            'travels through the cable (pin 6), so no second wire is needed.'], w2, color=AMBER,
            bg=colors.HexColor('#fff7e6')),
        note_box('If neither button pad reads 0 V (scanned button matrix)', [
            'A PC817 only switches one direction. Use a <b>PhotoMOS relay</b> instead (e.g. <b>AQY212EH</b>, '
            '<b>TLP222A</b> or <b>G3VM-61A1</b>, DIP-4/6): its output works either way round, so it connects '
            'directly across the two button pads with no A/B polarity. Input side wired exactly like the PC817 '
            '(check its datasheet\'s LED pins; keep R1 330 Ω).'], w2, color=ACCENT),
    ], gap=4)
    s.append(t)

    doc.build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else 'Z906_console_power_button_wiring.pdf')
