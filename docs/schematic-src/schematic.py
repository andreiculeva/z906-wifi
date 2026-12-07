"""Detailed schematic: Bluetooth receiver power switch (one channel)."""
import schemdraw
import schemdraw.elements as elm

schemdraw.use('matplotlib')
schemdraw.config(fontsize=10.5, lw=1.3)

BLUE = '#1565c0'
GREEN = '#2e7d32'
RED = '#c62828'
GREY = '#555555'


def T(d, xy, text, ha='left', va='center', size=10.5, color='black', bold=False):
    lbl = elm.Label().at(xy).label(text, halign=ha, valign=va, fontsize=size, color=color)
    d += lbl


def draw(path, channel=1):
    gpio = 'G26' if channel == 1 else 'G32'
    with schemdraw.Drawing(file=path, show=False, dpi=300) as d:
        RAIL = 9.0

        # ---------------- Atom Lite box
        d += elm.Rect(corner1=(-4.6, -0.6), corner2=(-1.0, 10.2), lw=1.6).at((0, 0))
        T(d, (-2.8, 6.8), 'M5Stack\nAtom Lite', ha='center', size=12)
        T(d, (-2.8, 5.4), '(Grove port:\nG26 · G32 · 5V · GND)', ha='center', size=9, color=GREY)
        pins = {'5V': RAIL, gpio: 4.0, 'GND': 0.6}
        for name, y in pins.items():
            T(d, (-1.25, y), name, ha='right', size=11)
            d += elm.Dot(open=True).at((-1.0, y))
        # Power input arrow
        d += elm.Line().at((-6.6, 7.6)).to((-4.6, 7.6)).color(RED).linewidth(2.6)
        T(d, (-6.7, 8.3), 'USB-C', ha='left', size=10, color=RED)
        T(d, (-6.7, 6.6), '5 V / 2 A\ncharger', ha='left', size=9, color=RED)

        # ---------------- +5 V rail
        d += elm.Line().at((-1.0, RAIL)).to((10.6, RAIL)).color(RED).linewidth(1.8)
        T(d, (2.6, RAIL + 0.45), '+5V  (charger → Atom Grove 5V)', size=10, color=RED)

        # C1 bulk capacitor near the Atom
        d += elm.Dot().at((0.8, RAIL))
        d += elm.Capacitor(polar=True).at((0.8, RAIL)).down().length(2.4)
        d += elm.Ground()
        T(d, (1.25, 7.8), 'C1\n470 µF / 10 V\nelectrolytic', size=9.5)

        # Atom GND
        d += elm.Line().at((-1.0, 0.6)).right().length(0.8)
        d += elm.Ground()

        # ---------------- Driver: G26 -> R2 -> base, R3 to GND
        d += elm.Line().at((-1.0, 4.0)).to((2.2, 4.0))
        d += elm.Resistor().at((2.2, 4.0)).to((5.2, 4.0))
        T(d, (3.7, 4.65), 'R2  1 kΩ', ha='center', size=10)
        d += elm.Dot().at((5.2, 4.0))
        d += elm.Resistor().at((5.2, 4.0)).down().length(2.4)
        d += elm.Ground()
        T(d, (4.55, 2.85), 'R3\n10 kΩ', ha='right', size=10)
        d += elm.Line().at((5.2, 4.0)).to((6.2, 4.0))
        q2 = elm.BjtNpn(circle=True).right().anchor('base').at((6.2, 4.0))
        d += q2
        c, e = q2.absanchors['collector'], q2.absanchors['emitter']
        T(d, (c.x + 0.35, 3.6), 'Q2  NPN\nBC547 / 2N3904', size=10)
        d += elm.Line().at(e).down().length(1.0)
        d += elm.Ground()

        # ---------------- Q1 P-MOSFET, source to rail, gate on the left
        xq1 = 10.6
        q1 = elm.PMos().right().scale(1.7).anchor('source').at((xq1, 8.2))
        d += q1
        gq, dq = q1.absanchors['gate'], q1.absanchors['drain']
        d += elm.Line().at((xq1, RAIL)).to((xq1, 8.2))
        d += elm.Dot().at((xq1, RAIL))
        T(d, (xq1 + 0.45, 7.2), 'Q1  P-MOSFET\nAO3401A\n(or NDP6020P)', size=10)
        T(d, (xq1 + 0.25, 8.45), 'S', size=8.5, color=GREY)
        T(d, (xq1 + 0.25, dq.y + 0.15), 'D', size=8.5, color=GREY)
        T(d, (gq.x - 0.05, gq.y + 0.3), 'G', ha='right', size=8.5, color=GREY)

        # Gate node: collector of Q2, R1 pull-up, gate of Q1
        xg = c.x
        d += elm.Line().at(c).to((xg, gq.y))
        d += elm.Dot().at((xg, gq.y))
        d += elm.Line().at((xg, gq.y)).to(gq)
        d += elm.Resistor().at((xg, gq.y)).to((xg, RAIL))
        d += elm.Dot().at((xg, RAIL))
        T(d, (xg - 0.35, 7.7), 'R1\n10 kΩ', ha='right', size=10)
        T(d, (xg + 0.2, gq.y - 0.45), 'GATE', size=8.5, color=GREY)

        # ---------------- Output to J1
        y_out = 4.6
        d += elm.Line().at(dq).to((xq1, y_out))
        d += elm.Line().at((xq1, y_out)).to((14.0, y_out)).color(RED).linewidth(1.8)
        T(d, (11.7, y_out + 0.4), '+5V_BT (switched)', size=10, color=RED)

        # J1 USB-A female breakout
        d += elm.Rect(corner1=(14.0, 1.2), corner2=(17.0, 5.4), lw=1.6).at((0, 0))
        T(d, (15.5, 6.0), f'J{channel}  USB-A female\nbreakout', ha='center', size=10)
        j1 = {'VBUS': y_out, 'D−': 3.7, 'D+': 2.8, 'GND': 1.9}
        for name, y in j1.items():
            T(d, (14.25, y), name, size=10)
            d += elm.Dot(open=True).at((14.0, y))
        for y in (3.7, 2.8):
            d += elm.Line().at((14.0, y)).left().length(0.5)
            T(d, (13.4, y), 'n.c.', ha='right', size=8.5, color=GREY)
        d += elm.Line().at((14.0, 1.9)).to((12.8, 1.9))
        d += elm.Ground()

        # Receiver
        d += elm.Line().at((17.0, 3.3)).to((19.4, 3.3)).color(BLUE).linewidth(3.2)
        T(d, (18.2, 3.85), "receiver's\nUSB cable", ha='center', size=9, color=BLUE)
        d += elm.Rect(corner1=(19.4, 1.9), corner2=(23.2, 4.7), lw=1.6).at((0, 0))
        T(d, (21.3, 3.3), 'Bluetooth\naudio receiver', ha='center', size=10.5)
        d += elm.Line().at((23.2, 3.3)).to((24.4, 3.3)).color(GREEN).linewidth(2.6)
        d += elm.Line().at((24.4, 3.3)).to((24.4, 1.4)).color(GREEN).linewidth(2.6)
        T(d, (24.6, 2.6), 'audio\ncable', size=9, color=GREEN)
        T(d, (24.4, 0.75), 'to the Z906 input\nchosen in the app', ha='center', size=9.5, color=GREEN)

        # Channel note
        T(d, (-4.6, -1.6),
          f'Channel {channel}: Atom pin {gpio}.  '
          + ('Second receiver: build the same circuit again on G32 (Q1′, Q2′, R1′–R3′, J2); C1 is shared.'
             if channel == 1 else ''),
          size=9.5, color=GREY)


if __name__ == '__main__':
    draw('schematic.png')
    draw('schematic.pdf')
