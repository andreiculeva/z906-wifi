"""Main DE-15 wiring diagram: male breakout (to subwoofer) <-> female breakout
(console cable) with pins 12, 13, 15 routed through the ESP32."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

RED, BLK, GREY, BLUE, ORG, PURP, GREEN, TEAL = ('#c62828', '#212121', '#9e9e9e', '#5c7fa3',
                                                '#ef6c00', '#7b1fa2', '#2e7d32', '#00838f')

# pin: (function text, colour, kind) ; kind: 'thru', 'esp32', 'nc'
PINS = {
    1: ('Headphones R (audio)', BLUE, 'thru'),
    2: ('Headphones L (audio)', BLUE, 'thru'),
    3: ('Audio ground', BLK, 'thru'),
    4: ('Aux R (console input, audio)', BLUE, 'thru'),
    5: ('Aux L (console input, audio)', BLUE, 'thru'),
    6: ('Ground', BLK, 'thru'),
    7: ('Not required, but recommended (pin 8 timing)', GREY, 'thru'),
    8: ('Amp presence (amp → console)', PURP, 'thru'),
    9: ('Console 3.3 V out (often absent in VGA cables)', GREY, 'thru'),
    10: ('Unused on the amp side — optional, may be left out', GREY, 'thru'),
    11: ('3.3 V supply (amp → console)  —  NOT to the ESP32', RED, 'thru'),
    12: ('', ORG, 'esp32'),
    13: ('', '#f9a825', 'esp32'),
    14: ('unused — leave unconnected', GREY, 'nc'),
    15: ('', TEAL, 'esp32'),
}

def y_of(pin):
    return 15.6 - pin * 0.82

fig, ax = plt.subplots(figsize=(14.5, 9.2), dpi=300)
ax.set_xlim(-1.2, 24.6); ax.set_ylim(-2.7, 16.4); ax.axis('off')

# ---------------------------------------------------------------- connectors
MX0, MX1 = 1.2, 3.4      # male column
FX0, FX1 = 20.0, 22.2    # female column
for x0, x1, title, sub in [(MX0, MX1, 'MALE DE-15', 'plugs into the\nsubwoofer'),
                           (FX0, FX1, 'FEMALE DE-15', 'console cable\nplugs in here')]:
    ax.add_patch(FancyBboxPatch((x0, y_of(15) - 0.6), x1 - x0, y_of(1) - y_of(15) + 1.2,
                                boxstyle='round,pad=0.02,rounding_size=0.25', fc='#eceff1', ec='#37474f', lw=1.8))
    ax.text((x0 + x1) / 2, y_of(1) + 1.25, title, ha='center', fontsize=11.5, weight='bold')
    ax.text((x0 + x1) / 2, y_of(15) - 1.25, sub, ha='center', va='top', fontsize=9, color='#455a64')
# arrows to sub / from console
ax.annotate('', xy=(-0.9, 9.4), xytext=(MX0, 9.4), arrowprops=dict(arrowstyle='-|>', lw=2.2, color='#37474f'))
ax.text(-0.9, 10.0, 'to\nsub-\nwoofer', fontsize=9, color='#37474f', ha='left', va='bottom')
ax.annotate('', xy=(FX1, 9.4), xytext=(24.4, 9.4), arrowprops=dict(arrowstyle='-|>', lw=2.2, color='#37474f'))
ax.text(23.0, 10.0, 'from\nconsole\ncable', fontsize=9, color='#37474f', ha='left', va='bottom')

for p in range(1, 16):
    y = y_of(p)
    for xt, side in [(MX1, 'r'), (FX0, 'l')]:
        ax.add_patch(Circle((xt, y), 0.12, fc='white', ec='#37474f', lw=1.3, zorder=5))
        ax.text(xt - 0.3 if side == 'r' else xt + 0.3, y, str(p), ha='right' if side == 'r' else 'left',
                va='center', fontsize=10, weight='bold')

# ---------------------------------------------------------------- straight-through pins
for p, (txt, col, kind) in PINS.items():
    y = y_of(p)
    if kind == 'thru':
        lw = 2.6 if col in (RED, BLK) else 1.9
        ax.plot([MX1 + 0.12, FX0 - 0.12], [y, y], color=col, lw=lw, solid_capstyle='round', zorder=2)
        ax.text(11.7, y + 0.13, f'{p}  {txt}', ha='center', va='bottom', fontsize=8.6, color='#263238')
    elif kind == 'nc':
        for x0, x1 in [(MX1 + 0.12, MX1 + 0.6), (FX0 - 0.6, FX0 - 0.12)]:
            ax.plot([x0, x1], [y, y], color=GREY, lw=1.4)
        ax.text(MX1 + 0.7, y, '×', va='center', fontsize=11, color=GREY)
        ax.text(FX0 - 0.7, y, '×', va='center', ha='right', fontsize=11, color=GREY)
        ax.text(11.7, y, f'{p}  {txt}', ha='center', va='center', fontsize=8.6, color='#757575')

# Ground symbol tapped from pin 6 (all grounds are common)
gx = 7.0
y6 = y_of(6)
ax.plot([gx, gx], [y6, y6 - 0.25], color=BLK, lw=2)
for i, w in enumerate([0.34, 0.22, 0.10]):
    ax.plot([gx - w, gx + w], [y6 - 0.25 - i * 0.09] * 2, color=BLK, lw=1.6)
ax.add_patch(Circle((gx, y6), 0.09, fc=BLK, zorder=6))

# ---------------------------------------------------------------- ESP32 box
AX0, AX1, AY0, AY1 = 3.9, 19.5, -1.9, 0.9
ax.add_patch(FancyBboxPatch((AX0, AY0), AX1 - AX0, AY1 - AY0, boxstyle='round,pad=0.02,rounding_size=0.3',
                            fc='#fff8e1', ec='#f57f17', lw=2))
ax.text((AX0 + AX1) / 2, -0.45, 'M5Stack Atom Lite', ha='center', fontsize=13, weight='bold')
ax.text((AX0 + AX1) / 2, -1.15, 'All six signals on the 2.54 mm header · firmware 1.1.2 or newer',
        ha='center', fontsize=9, color='#5d4037')

# routes: (pin, side, x_vertical, esp32 label, direction 'down' = into ESP32)
routes = [
    (15, 'm', 4.4, 'G25', 'up', 'pin 15: ESP32 drives\n"console present" to amp'),
    (13, 'm', 5.1, 'G23', 'up', 'pin 13: ESP32 TX → amp RX'),
    (12, 'm', 5.8, 'G33', 'down', 'pin 12: amp TX → ESP32 RX'),
    (12, 'f', 17.6, 'G19', 'up', 'pin 12: ESP32 TX → console RX'),
    (13, 'f', 18.3, 'G22', 'down', 'pin 13: console TX → ESP32 RX'),
    (15, 'f', 19.0, 'G21', 'down', 'pin 15: console "on" → ESP32'),
]
for pin, side, xv, lbl, d, desc in routes:
    y = y_of(pin)
    col = PINS[pin][1]
    xs = MX1 + 0.12 if side == 'm' else FX0 - 0.12
    ax.plot([xs, xv], [y, y], color=col, lw=2.4, solid_capstyle='round')
    ax.plot([xv, xv], [y, AY1], color=col, lw=2.4, solid_capstyle='round')
    ax.add_patch(Circle((xv, AY1), 0.12, fc='white', ec='#f57f17', lw=1.5, zorder=6))
    ax.text(xv, AY1 - 0.3, lbl, ha='center', va='top', fontsize=10, weight='bold', color='#bf360c')
    ym = (y + AY1) / 2 + (0.35 if pin == 12 else 0)
    if d == 'down':
        ax.annotate('', xy=(xv, ym - 0.3), xytext=(xv, ym + 0.3),
                    arrowprops=dict(arrowstyle='-|>', color=col, lw=2, mutation_scale=16))
    else:
        ax.annotate('', xy=(xv, ym + 0.3), xytext=(xv, ym - 0.3),
                    arrowprops=dict(arrowstyle='-|>', color=col, lw=2, mutation_scale=16))
# route descriptions
ax.text(6.3, y_of(12) - 0.05, 'pin 12  amp TX  →  ESP32 G33 (RX)', fontsize=8.8, va='center', color='#bf360c')
ax.text(6.3, y_of(13) - 0.0, 'pin 13  amp RX  ←  ESP32 G23 (TX)', fontsize=8.8, va='center', color='#bf360c')
ax.text(6.3, y_of(15) + 0.0, 'pin 15  "console present"  ←  ESP32 G25', fontsize=8.8,
        va='center', color='#006064')
ax.text(17.1, y_of(12) - 0.05, 'ESP32 G19 (TX)  →  console RX  pin 12', fontsize=8.8, va='center', ha='right',
        color='#bf360c')
ax.text(17.1, y_of(13), 'ESP32 G22 (RX)  ←  console TX  pin 13', fontsize=8.8, va='center', ha='right',
        color='#bf360c')
ax.text(17.1, y_of(15), 'ESP32 G21  ←  console "on"  pin 15', fontsize=8.8, va='center', ha='right',
        color='#006064')

# ESP32 GND + power
ax.add_patch(Circle((11.7, AY1), 0.12, fc='white', ec='#f57f17', lw=1.5, zorder=6))
ax.text(11.7, AY1 - 0.3, 'GND', ha='center', va='top', fontsize=10, weight='bold', color='#bf360c')
ax.plot([11.7, 11.7], [AY1, AY1 + 0.35], color=BLK, lw=2)
for i, w in enumerate([0.34, 0.22, 0.10]):
    ax.plot([11.7 - w, 11.7 + w], [AY1 + 0.35 - i * 0.09 + 0.18] * 2, color=BLK, lw=1.6)
ax.text(12.1, AY1 + 0.45, 'ESP32 GND = pin 6 (wire it to the\nmale breakout\'s pin-6 terminal)',
        fontsize=8.3, va='center', color='#263238')
ax.text(11.7, AY0 - 0.35, 'USB-C power  ←  5 V / 2 A charger (shared with the Bluetooth switch board)',
        fontsize=9, va='center', ha='center', color=RED)

fig.savefig('wiring.png', bbox_inches='tight', pad_inches=0.06)
