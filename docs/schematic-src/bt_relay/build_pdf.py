"""Builds Z906_Bluetooth_relay_wiring.pdf (A4 landscape, 3 sheets)."""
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
    canvas.drawString(MARGIN, 8 * mm, 'Z906 Wi-Fi bridge · Bluetooth receiver on a relay (ESP32 G26) · rev. 1.2 (receiver on its own charger) · 11 Dec 2026')
    canvas.drawRightString(PAGE[0] - MARGIN, 8 * mm, f'Sheet {doc.page} of {SHEETS}')
    canvas.setStrokeColor(LINE)
    canvas.line(MARGIN, 11 * mm, PAGE[0] - MARGIN, 11 * mm)
    canvas.restoreState()


def row(cells, widths):
    return Table([cells], colWidths=widths, style=[('VALIGN', (0, 0), (-1, -1), 'TOP'),
                                                   ('LEFTPADDING', (0, 0), (-1, -1), 0),
                                                   ('RIGHTPADDING', (0, 0), (-2, -1), 5)])


def build(out):
    here = os.path.dirname(os.path.abspath(__file__))
    doc = SimpleDocTemplate(out, pagesize=PAGE, leftMargin=MARGIN, rightMargin=MARGIN,
                            topMargin=10 * mm, bottomMargin=14 * mm,
                            title='Z906 Bluetooth receiver on a relay: wiring', author='Z906 Wi-Fi bridge')
    s = []

    # ---------------- Sheet 1
    s.append(Paragraph('Bluetooth receiver switched by a relay: wiring', H1))
    s.append(Paragraph('The 5 V supply feeds the ESP32 and the relay (J1 = common +5 V, J2 = common GND). The Bluetooth '
                       'receiver keeps <b>its own USB charger</b>: the relay\'s contacts switch that charger\'s +5 V, so '
                       'the receiver has no electrical connection to the ESP32 side: no ground loop, no Wi-Fi noise in '
                       'the audio. Terminal order as on your board (left: NO, COM, NC · right: IN, DC−, DC+).', SUB))
    s.append(img(os.path.join(here, 'bt_relay_wiring.png'), W))
    s.append(PageBreak())

    # ---------------- Sheet 2
    s.append(Paragraph('Connection list, power and settings', H1))
    s.append(Spacer(1, 3))
    conn = [
        ['#', 'From', 'To', 'Wire', 'Notes'],
        ['1', 'PSU +5 V', 'J1 (common +5 V)', 'red', '0.5 mm² (AWG 20) or thicker from the supply to J1'],
        ['2', 'PSU − (GND)', 'J2 (common GND)', 'black', 'same gauge as #1'],
        ['3', 'J1', 'ESP32 Grove <b>5V</b> (red)', 'red', 'powers the ESP32 (see "USB and the 5 V supply" below)'],
        ['4', 'J2', 'ESP32 Grove <b>GND</b> (black)', 'black', ''],
        ['5', 'ESP32 Grove <b>G26</b> (yellow)', 'Relay <b>IN</b>', 'yellow', '3.3 V signal: high = receiver on'],
        ['6', 'J1', 'Relay <b>DC+</b>', 'red', 'powers the relay coil'],
        ['7', 'J2', 'Relay <b>DC−</b>', 'black', ''],
        ['8', 'Receiver charger <b>+5 V</b> (red)', 'Relay <b>COM</b>', 'red', 'the receiver\'s own USB charger, <b>not</b> J1'],
        ['9', 'Relay <b>NO</b>', 'Receiver <b>+5 V</b>', 'red', 'switched +5 V'],
        ['10', 'Receiver charger <b>GND</b> (black)', 'Receiver <b>GND</b>', 'black', '<b>not</b> to J2: keep the receiver separate'],
        ['—', 'Relay <b>NC</b>', '—', '—', 'not used'],
        ['—', 'ESP32 Grove <b>G32</b> (white)', '—', '—', 'not used (spare); insulate the wire end'],
    ]
    s.append(table(conn, [9 * mm, 52 * mm, 52 * mm, 17 * mm, W - 130 * mm]))
    s.append(Spacer(1, 6))
    w3 = (W - 10) / 3
    s.append(row([
        note_box('Settings on the relay board', [
            '<b>Jumper on H</b> (high-level trigger): G26 at 3.3 V → relay on → receiver on; G26 at 0 V → off.',
            'With the jumper on L the relay would be <b>on</b> whenever the ESP32 is off or rebooting.',
            'The green/red LEDs on the board: PWR = board powered; the other lights when the relay is on.'], w3,
            color=GREEN, bg=colors.HexColor('#edf7ee')),
        note_box('USB and the 5 V supply', [
            'ESP32 powered by this supply (wire #3) <b>and</b> plugged into the mini PC by USB: use a USB cable '
            'with its <b>red (+5 V) wire cut</b> (or a USB "power blocker"), so the two supplies don\'t feed each '
            'other. Data still works.',
            'Or leave wire #3 off while it is on USB: USB powers the ESP32; keep wire #4 (GND) connected.'], w3,
            color=RED, bg=colors.HexColor('#fdecea')),
        note_box('Current (5 V supply)', [
            'Main 5 V supply: ESP32 0.1 A (up to 0.4 A in Wi-Fi bursts) + relay coil 0.08 A → about 0.5 A peak; '
            '<b>1 A</b> or more is fine.',
            'The receiver (0.15 A) runs from its own charger.',
            'Joins: lever connectors (e.g. WAGO 221), a screw terminal strip, or soldered and heat-shrunk.'], w3),
    ], [w3 + 5, w3 + 5, w3]))
    s.append(PageBreak())

    # ---------------- Sheet 3
    s.append(Paragraph('Grove port, testing and firmware', H1))
    s.append(Spacer(1, 3))
    grove = [
        ['Grove pin', 'Wire colour (M5Stack cable)', 'ESP32 signal', 'Goes to'],
        ['1', 'black', 'GND', 'J2 (common GND)'],
        ['2', 'red', '5V', 'J1 (common +5 V)'],
        ['3', 'yellow', 'G26', 'relay IN'],
        ['4', 'white', 'G32', 'nothing (spare)'],
    ]
    s.append(row([table(grove, [22 * mm, 50 * mm, 26 * mm, 40 * mm]),
                  note_box('Check before connecting', [
                      'Colours can differ between cables. Confirm with the labels on the ESP32\'s case '
                      '(G26 · G32 · 5V · GND next to the Grove socket) or with a multimeter: 5 V between red and '
                      'black with the ESP32 powered.',
                      'The Grove socket is 2.0 mm pitch: use a Grove-to-Dupont cable or cut a Grove cable; normal '
                      'jumper wires don\'t fit it.'], W - 144 * mm, color=AMBER, bg=colors.HexColor('#fff7e6'))],
                 [144 * mm, W - 144 * mm]))
    s.append(Spacer(1, 6))
    tests = [
        ['Test', 'How', 'Expected'],
        ['1. Power', 'Main supply on, receiver charger unplugged.',
         'ESP32 LED lights; relay board PWR LED on; relay LED off, no click.'],
        ['2. Relay by hand', 'Disconnect G26 from IN. Touch IN briefly to J1 (+5 V), then release.',
         'Click on, relay LED on; click off when released. (With jumper on H.)'],
        ['3. Switched output', 'Multimeter between NO and GND while doing test 2.',
         '0 V released, 5 V while IN is high.'],
        ['4. Receiver', 'Plug in the receiver\'s charger (#8–#10), reconnect G26 → IN.',
         'Receiver stays off until the firmware switches the relay (below).'],
    ]
    s.append(table(tests, [34 * mm, 105 * mm, W - 139 * mm]))
    s.append(Spacer(1, 6))
    s.append(note_box('Firmware', [
        'The relay output (G26) is not switched by the firmware yet. Tell Claude which Z906 input the receiver '
        'is connected to (1 = 5.1 3.5 mm, 2 = RCA, 3 = Optical 1, 4 = Optical 2, 5 = Coax, 6 = AUX): the ESP32 will '
        'then switch it on when that input is selected and the speakers are on, and off otherwise, with a '
        'manual on/off in the app.'], W, color=ACCENT))

    doc.build(s, onFirstPage=footer, onLaterPages=footer)


if __name__ == '__main__':
    build(sys.argv[1] if len(sys.argv) > 1 else 'Z906_Bluetooth_relay_wiring.pdf')
