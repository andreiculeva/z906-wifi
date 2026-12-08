"""Schematic: Atom presses the Z906 console power button through a PC817."""
import schemdraw
import schemdraw.elements as elm

schemdraw.use('matplotlib')
schemdraw.config(fontsize=10.5, lw=1.3)

BLUE = '#1565c0'
GREEN = '#2e7d32'
RED = '#c62828'
GREY = '#555555'
ORANGE = '#ef6c00'


def T(d, xy, text, ha='left', va='center', size=10.5, color='black'):
    d += elm.Label().at(xy).label(text, halign=ha, valign=va, fontsize=size, color=color)


def draw(path):
    with schemdraw.Drawing(file=path, show=False, dpi=300) as d:
        YS, YG = 6.0, 1.0   # signal / ground rows

        # ---- Atom Lite
        d += elm.Rect(corner1=(-4.2, -0.2), corner2=(-1.0, 8.4), lw=1.6).at((0, 0))
        T(d, (-2.6, 7.3), 'M5Stack\nAtom Lite', ha='center', size=12)
        T(d, (-2.6, 3.6), 'Grove port\n(G32 pin)', ha='center', size=9, color=GREY)
        T(d, (-1.2, YS), 'G32', ha='right', size=11)
        T(d, (-1.2, YG), 'GND', ha='right', size=11)
        d += elm.Dot(open=True).at((-1.0, YS))
        d += elm.Dot(open=True).at((-1.0, YG))

        # ---- adapter box
        d += elm.Rect(corner1=(-0.4, -0.6), corner2=(6.6, 8.8), lw=1.0, ls='--').at((0, 0)).color(GREY)
        T(d, (3.1, 8.3), 'DE-15 adapter (next to the Atom)', ha='center', size=10, color=GREY)
        d += elm.Line().at((-1.0, YS)).to((0.6, YS)).color(GREEN)
        d += elm.Resistor().at((0.6, YS)).to((3.6, YS)).color(GREEN)
        T(d, (2.1, YS + 0.65), 'R1  330 Ω', ha='center', size=10.5)
        T(d, (2.1, YS - 0.75), '¼ W, any tolerance', ha='center', size=8.5, color=GREY)
        d += elm.Line().at((3.6, YS)).to((6.6, YS)).color(GREEN)
        T(d, (5.1, YS + 0.45), 'female 14', ha='center', size=9.5, color=GREEN)
        d += elm.Dot(open=True).at((6.6, YS))
        d += elm.Line().at((-1.0, YG)).to((6.6, YG))
        T(d, (2.6, YG + 0.45), 'GND (already wired: female 6)', ha='center', size=9.5)
        d += elm.Dot(open=True).at((6.6, YG))

        # ---- console cable
        d += elm.Line().at((6.6, YS)).to((9.4, YS)).color(GREEN).linewidth(2.2)
        d += elm.Line().at((6.6, YG)).to((9.4, YG)).linewidth(2.2)
        T(d, (8.0, YS + 0.5), 'cable pin 14', ha='center', size=9.5, color=GREEN)
        T(d, (8.0, YG + 0.5), 'cable pin 6', ha='center', size=9.5)
        T(d, (8.0, 3.5), 'console\ncable\n(existing)', ha='center', size=9, color=GREY)

        # ---- console box
        d += elm.Rect(corner1=(9.4, -1.4), corner2=(24.6, 8.8), lw=1.6).at((0, 0))
        T(d, (17.0, 8.3), 'INSIDE THE CONSOLE', ha='center', size=11)
        d += elm.Dot(open=True).at((9.4, YS))
        d += elm.Dot(open=True).at((9.4, YG))

        # optocoupler
        o = elm.Optocoupler(box=True).at((13.2, 4.0)).anchor('anode').scale(1.25)
        d += o
        a, k, c, e = o.anchors['anode'], o.anchors['cathode'], o.anchors['collector'], o.anchors['emitter']
        d += elm.Line().at((9.4, YS)).to((11.6, YS)).color(GREEN)
        d += elm.Line().at((11.6, YS)).to((11.6, o.absanchors['anode'][1])).color(GREEN)
        d += elm.Line().at((11.6, o.absanchors['anode'][1])).to(o.absanchors['anode']).color(GREEN)
        T(d, (11.75, YS + 0.45), '→ U1 pin 1 (anode)', size=9.5, color=GREEN)
        k_xy = o.absanchors['cathode']
        d += elm.Line().at(k_xy).to((11.6, k_xy[1]))
        d += elm.Line().at((11.6, k_xy[1])).to((11.6, YG))
        d += elm.Line().at((9.4, YG)).to((11.6, YG))
        d += elm.Dot().at((11.6, YG))
        T(d, (11.75, YG - 0.45), 'U1 pin 2 (cathode) → console GND', size=9.5)
        T(d, (14.9, 6.9), 'U1  PC817  (dot = pin 1)', ha='center', size=10)

        cx, cy = o.absanchors['collector']
        ex, ey = o.absanchors['emitter']
        XB = 20.4
        # collector -> button "hot" pad
        d += elm.Line().at((cx, cy)).to((cx + 0.6, cy)).color(ORANGE)
        d += elm.Line().at((cx + 0.6, cy)).to((cx + 0.6, YS + 0.6)).color(ORANGE)
        d += elm.Line().at((cx + 0.6, YS + 0.6)).to((XB, YS + 0.6)).color(ORANGE)
        T(d, (cx + 0.75, YS + 1.0), 'U1 pin 4 (collector) → A', size=9.5, color=ORANGE)
        # emitter -> button GND pad
        d += elm.Line().at((ex, ey)).to((cx + 0.6, ey)).color(BLUE)
        d += elm.Line().at((cx + 0.6, ey)).to((cx + 0.6, YG - 0.6)).color(BLUE)
        d += elm.Line().at((cx + 0.6, YG - 0.6)).to((XB, YG - 0.6)).color(BLUE)
        T(d, (cx + 0.75, YG - 1.0), 'U1 pin 3 (emitter) → B', size=9.5, color=BLUE)

        # existing button
        d += elm.Dot().at((XB, YS + 0.6))
        d += elm.Dot().at((XB, YG - 0.6))
        d += elm.Button().at((XB, YS + 0.6)).to((XB, YG - 0.6))
        T(d, (XB + 0.55, 3.3), 'POWER\nbutton\n(existing)', size=9.5)
        T(d, (XB + 0.3, YS + 0.6), 'pad A  (≈ 3.3 V)', size=9.5, color=ORANGE)
        T(d, (XB + 0.3, YG - 0.6), 'pad B  (0 V)', size=9.5, color=BLUE)
        # MCU side (existing, grey)
        d += elm.Line().at((XB, YS + 0.6)).to((XB, 7.6)).color(GREY).linestyle('--')
        T(d, (XB + 0.2, 7.75), 'to console MCU\n(pull-up, existing)', size=8.5, color=GREY)
        d += elm.Line().at((XB, YG - 0.6)).to((XB, -1.0)).color(GREY).linestyle('--')
        T(d, (XB + 0.2, -0.95), 'console GND', size=8.5, color=GREY)


if __name__ == '__main__':
    draw('console_button_schematic.png')
