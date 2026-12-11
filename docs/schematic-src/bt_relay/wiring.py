"""Physical wiring drawing: PSU, Atom Lite (Grove), relay module, BT receiver.
Two common rails (+5 V, GND); crossings without a dot are not connected (drawn as hops)."""
import matplotlib
matplotlib.use('Agg')
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle

RED, BLACK, YEL, WHITE = '#d32f2f', '#212121', '#f9a825', '#9e9e9e'
SW = '#8e24aa'      # switched +5 V
ISO = '#ef6c00'     # receiver's own supply +5 V
IGND = '#5d4037'    # receiver's own supply GND
GREEN = '#2e7d32'
GREY = '#616161'
LW = 3.4


def box(ax, x0, y0, x1, y1, fc, ec='#212121', lw=1.6, r=0.18):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle=f'round,pad=0,rounding_size={r}',
                                fc=fc, ec=ec, lw=lw, zorder=2))


def T(ax, x, y, s, **k):
    k.setdefault('fontsize', 10.5)
    k.setdefault('zorder', 7)
    ax.text(x, y, s, **k)


def wire(ax, pts, color, lw=LW, z=3):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, solid_capstyle='round', solid_joinstyle='round', zorder=z)


def vhop(ax, x, y_from, y_to, hop_ys, color, r=0.28):
    """Vertical wire from y_from to y_to that hops (semicircle) over horizontal lines at hop_ys."""
    ys = sorted([y_from, y_to])
    pts_y = [y_from]
    segs = []
    cur = y_from
    step = -1 if y_to < y_from else 1
    for hy in sorted(hop_ys, reverse=(step < 0)):
        a, b = hy - step * r, hy + step * r
        segs.append([(x, cur), (x, a)])
        th = np.linspace(0, np.pi, 30)
        arc = [(x + r * np.sin(t), hy - step * r * np.cos(t)) for t in th]
        segs.append(arc)
        cur = b
    segs.append([(x, cur), (x, y_to)])
    for s in segs:
        wire(ax, s, color)


def term(ax, x, y, label, side, fs=10.5):
    ax.add_patch(Rectangle((x - 0.33, y - 0.28), 0.66, 0.56, fc='#1e88e5', ec='#0d3c78', lw=1.2, zorder=4))
    ax.add_patch(Circle((x, y), 0.17, fc='#eceff1', ec='#607d8b', lw=1, zorder=5))
    if side == 'in':   # label inside the board
        T(ax, x + (0.5 if x < 13 else -0.5), y, label, ha='left' if x < 13 else 'right', va='center',
          fontsize=fs, fontweight='bold', color='white')


def dot(ax, x, y, c):
    ax.add_patch(Circle((x, y), 0.15, fc=c, ec='#212121', lw=0.8, zorder=8))


def draw(path):
    fig, ax = plt.subplots(figsize=(16, 9.6), dpi=220)
    ax.set_xlim(-0.6, 31.2)
    ax.set_ylim(0.0, 14.6)
    ax.axis('off')

    Y5, YG = 4.6, 2.0                       # rails
    # ---------------- rails
    wire(ax, [(17.4, Y5), (25.4, Y5)], RED, lw=6)
    wire(ax, [(17.4, YG), (26.0, YG)], BLACK, lw=6)
    T(ax, 23.2, Y5 - 0.55, 'common +5 V  (J1)', ha='center',
      color=RED, fontweight='bold', fontsize=10)
    T(ax, 21.7, YG - 0.62, 'common GND  (J2)', ha='center', color=BLACK, fontweight='bold', fontsize=10)

    # ---------------- PSU (bottom right)
    box(ax, 26.0, 0.6, 30.6, 3.9, '#eceff1')
    T(ax, 28.6, 2.85, '5 V power\nsupply, ≥ 2 A', ha='center', va='center', fontsize=11.5, fontweight='bold')
    dot(ax, 26.0, 3.3, RED); T(ax, 26.3, 3.3 - 0.02, '+', va='center', fontsize=13, fontweight='bold', color=RED)
    dot(ax, 26.0, YG, BLACK); T(ax, 26.3, YG, '−', va='center', fontsize=14, fontweight='bold')
    wire(ax, [(26.0, 3.3), (25.4, 3.3), (25.4, Y5)], RED)

    # ---------------- Relay module (photo orientation)
    RX0, RX1, RY0, RY1 = 9.0, 17.0, 6.0, 11.4
    box(ax, RX0, RY0, RX1, RY1, '#e53935', ec='#8e0000', lw=1.8, r=0.22)
    box(ax, 11.3, 6.9, 14.7, 10.5, '#42a5f5', ec='#0d47a1', lw=1.4, r=0.08)
    T(ax, 13.0, 8.9, 'SONGLE\nSRD-05VDC-SL-C', ha='center', va='center', fontsize=9, color='white', fontweight='bold')
    T(ax, 13.0, 7.5, 'relay\n(5 V coil)', ha='center', va='center', fontsize=8.5, color='white')
    T(ax, 13.0, RY1 + 0.25, 'Relay module  (as in your photo)', ha='center', fontsize=11, fontweight='bold')
    LT, RT = RX0 + 0.6, RX1 - 0.6
    yNO, yCOM, yNC = 10.4, 8.7, 7.0
    yIN, yDCm, yDCp = 10.4, 8.7, 7.0
    for n, y in (('NO', yNO), ('COM', yCOM), ('NC', yNC)):
        term(ax, LT, y, n, 'in')
    for n, y in (('IN', yIN), ('DC−', yDCm), ('DC+', yDCp)):
        term(ax, RT, y, n, 'in')
    # jumper
    ax.add_patch(Rectangle((14.9, 6.2), 1.2, 0.45, fc='#212121', zorder=4))
    ax.add_patch(Rectangle((15.55, 6.22), 0.5, 0.41, fc='#fdd835', ec='#212121', zorder=5))
    T(ax, 14.8, 6.42, 'L', ha='right', va='center', fontsize=9, color='white', fontweight='bold')
    T(ax, 16.25, 6.42, 'H', ha='left', va='center', fontsize=9, color='white', fontweight='bold')
    ax.annotate('jumper on H', xy=(15.8, 6.2), xytext=(15.4, 5.35), fontsize=10, fontweight='bold', color=GREEN,
                ha='center', zorder=9, arrowprops=dict(arrowstyle='->', color=GREEN, lw=1.6))
    T(ax, 8.85, yNC - 0.05, 'not\nused', ha='right', va='center', fontsize=8, color=GREY)

    # ---------------- Atom Lite (right), Grove pins on its left side
    AX0, AX1, AY0, AY1 = 21.2, 25.6, 7.0, 12.6
    box(ax, AX0, AY0, AX1, AY1, '#f5f5f5')
    T(ax, 23.6, 11.9, 'M5Stack\nAtom Lite', ha='center', va='center', fontsize=12, fontweight='bold')
    T(ax, 23.6, 10.55, 'Grove port\n(HY2.0-4P)', ha='center', va='center', fontsize=9, color=GREY)
    T(ax, 23.4, 7.55, 'USB-C: see sheet 2', ha='center', va='center', fontsize=8.5, color=GREY)
    gp = [('G26', YEL, yIN), ('G32', WHITE, 9.75), ('5V', RED, 9.1), ('GND', BLACK, 8.45)]
    for n, c, y in gp:
        ax.add_patch(Rectangle((AX0 - 0.05, y - 0.2), 0.55, 0.4, fc=c, ec='#212121', lw=0.8, zorder=5))
        T(ax, AX0 + 0.62, y, n + ('  (not used)' if n == 'G32' else ''), va='center', fontsize=9.5, fontweight='bold')

    # G26 -> IN
    wire(ax, [(AX0, yIN), (RT, yIN)], YEL)
    T(ax, 19.1, yIN + 0.28, 'G26 → IN  (yellow)', ha='center', fontsize=9.5, color='#a66f00', fontweight='bold')
    # Atom 5V -> +5V rail
    wire(ax, [(AX0, 9.1), (20.4, 9.1), (20.4, Y5)], RED)
    dot(ax, 20.4, Y5, RED)
    # Atom GND -> GND rail (hops over +5V rail)
    wire(ax, [(AX0, 8.45), (20.9, 8.45)], BLACK)
    vhop(ax, 20.9, 8.45, YG, [Y5], BLACK)
    dot(ax, 20.9, YG, BLACK)
    # DC+ -> +5V rail
    wire(ax, [(RT, yDCp), (18.0, yDCp), (18.0, Y5)], RED)
    dot(ax, 18.0, Y5, RED)
    # DC- -> GND rail (hop)
    wire(ax, [(RT, yDCm), (18.7, yDCm)], BLACK)
    vhop(ax, 18.7, yDCm, YG, [Y5], BLACK)
    dot(ax, 18.7, YG, BLACK)
    # COM <- receiver's own charger +5 V
    CH0, CH1 = 3.4, 5.6
    box(ax, 1.4, CH0, 5.2, CH1, '#fff3e0', ec='#e65100')
    T(ax, 3.3, CH0 + 1.45, "Receiver's own\nUSB charger (5 V)", ha='center', va='center', fontsize=10, fontweight='bold')
    T(ax, 3.3, CH0 + 0.45, 'the one it used before', ha='center', va='center', fontsize=8.5, color=GREY)
    dot(ax, 5.2, CH0 + 1.6, ISO); T(ax, 5.35, CH0 + 1.95, '+', fontsize=12, color=ISO, fontweight='bold')
    dot(ax, 1.4, CH0 + 0.6, IGND); T(ax, 1.15, CH0 + 0.2, '−', ha='right', fontsize=13, color=IGND, fontweight='bold')
    wire(ax, [(5.2, CH0 + 1.6), (7.6, CH0 + 1.6), (7.6, yCOM), (LT, yCOM)], ISO)
    T(ax, 7.25, 6.9, 'charger + → COM', ha='center', va='center', rotation=90, fontsize=9.5, color=ISO, fontweight='bold')
    # isolated area
    ax.add_patch(FancyBboxPatch((-0.2, 2.9), 8.95, 9.0, boxstyle='round,pad=0,rounding_size=0.3', fc='none',
                                ec='#e65100', lw=1.6, ls=(0, (5, 4)), zorder=1))
    T(ax, 0.0, 12.55, 'Receiver circuit: own supply, joined to the rest only\nthrough the relay contacts (NO, COM)',
      fontsize=9.5, color='#e65100', fontweight='bold')

    # ---------------- Receivers (left)
    def receiver(y0, label):
        box(ax, 1.4, y0, 5.2, y0 + 2.2, '#e8eaf6')
        T(ax, 3.3, y0 + 1.65, label, ha='center', fontsize=10.5 if len(label) > 14 else 11, fontweight='bold')
        T(ax, 3.3, y0 + 1.1, '5 V, 150 mA', ha='center', fontsize=9, color=GREY)
        T(ax, 3.3, y0 + 0.55, 'audio → Z906 input', ha='center', fontsize=8.5, color=GREY)
        dot(ax, 5.2, y0 + 1.6, SW); T(ax, 5.35, y0 + 1.15, '+5 V', fontsize=8.5, color=SW, fontweight='bold')
        dot(ax, 1.4, y0 + 0.5, IGND); T(ax, 1.55, y0 + 0.08, 'GND', fontsize=8, fontweight='bold')
    receiver(8.8, 'BT receiver')
    # NO -> receiver (switched)
    wire(ax, [(LT, yNO), (5.2, yNO)], SW)
    T(ax, 7.2, yNO + 0.32, 'NO → receiver', ha='center', fontsize=9, color=SW, fontweight='bold')
    # receiver GND -> its own charger (NOT the common GND)
    wire(ax, [(1.4, 9.3), (0.4, 9.3), (0.4, CH0 + 0.6), (1.4, CH0 + 0.6)], IGND)

    # ---------------- legend
    lx, ly = 26.4, 13.9
    T(ax, lx, ly, 'Wires', fontsize=11, fontweight='bold')
    for i, (c, t) in enumerate([(RED, 'Atom side +5 V'), (BLACK, 'Atom side GND (common)'), (YEL, 'G26 signal (3.3 V)'),
                                 (ISO, "receiver charger +5 V"), (SW, '+5 V switched by the relay'),
                                 (IGND, "receiver charger GND")]):
        y = ly - 0.6 - i * 0.55
        wire(ax, [(lx, y), (lx + 1.0, y)], c, lw=4.5)
        T(ax, lx + 1.25, y, t, va='center', fontsize=9.5)
    dot(ax, lx + 0.15, ly - 4.25, '#9e9e9e'); T(ax, lx + 0.45, ly - 4.25, 'joined', va='center', fontsize=9, color=GREY)
    th = np.linspace(0, np.pi, 20)
    ax.plot([lx + 1.75, lx + 2.35], [ly - 4.25, ly - 4.25], color=GREY, lw=2, zorder=3)
    ax.plot([lx + 2.05 + 0.18 * np.sin(t) for t in th], [ly - 4.25 - 0.18 * np.cos(t) for t in th], color=GREY, lw=2, zorder=3)
    T(ax, lx + 2.6, ly - 4.25, 'hop: crossing, not joined', va='center', fontsize=9, color=GREY)
    fig.savefig(path, bbox_inches='tight', pad_inches=0.08)


if __name__ == '__main__':
    draw('bt_relay_wiring.png')
