import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

RED, BLK, YEL, ORG, BLUE, GREEN, GREY = '#c62828', '#222222', '#e0a800', '#ef6c00', '#1565c0', '#2e7d32', '#9e9e9e'

fig, ax = plt.subplots(figsize=(13.5, 6.2), dpi=300)
ax.set_xlim(0, 27); ax.set_ylim(0, 12.4); ax.axis('off')

def box(x, y, w, h, title, sub='', fc='#f5f7fa', ec='#37474f', dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.25',
                                fc=fc, ec=ec, lw=1.6, ls='--' if dashed else '-'))
    ax.text(x + w / 2, y + h / 2 + (0.28 if sub else 0), title, ha='center', va='center', fontsize=11, weight='bold')
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.42, sub, ha='center', va='center', fontsize=8.5, color='#455a64')

def wire(pts, color, lw=2.4, ls='-', label=None, lx=None, ly=None, lc=None, ha='center'):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=color, lw=lw, ls=ls, solid_capstyle='round')
    if label:
        ax.text(lx, ly, label, fontsize=8.5, color=lc or color, ha=ha, va='center')

# Blocks
box(0.3, 8.2, 3.6, 2.2, 'USB charger', '5 V, ≥ 2 A\n(isolated, branded)')
box(6.0, 7.2, 4.0, 4.2, 'ESP32\n(Atom Lite)', 'bridge firmware')
box(12.6, 7.4, 4.2, 3.8, 'Switch board', 'Q1, Q2, R1–R3\n(perfboard)')
box(19.0, 8.2, 3.0, 2.2, 'J1', 'USB-A female\nbreakout')
box(23.4, 8.0, 3.3, 2.6, 'Bluetooth\nreceiver 1', '5 V USB powered')
box(6.0, 1.0, 4.0, 3.0, 'DE-15 adapter', 'male + female\n(see main README)', fc='#eceff1')
box(0.3, 1.0, 3.6, 3.0, 'Z906 console', '', fc='#eceff1')
box(12.6, 0.4, 6.4, 3.6, 'Z906 subwoofer', 'amplifier + inputs', fc='#eceff1')
box(19.0, 4.4, 3.0, 2.2, 'J2', 'USB-A breakout\n(optional)', dashed=True)
box(23.4, 4.2, 3.3, 2.6, 'Bluetooth\nreceiver 2', 'optional', dashed=True)

# Power
wire([(3.9, 9.3), (6.0, 9.3)], RED, lw=3.4, label='USB-C cable', lx=4.95, ly=9.75)
# ESP32 Grove port -> switch board
wire([(10.0, 10.6), (12.6, 10.6)], RED, label='5V', lx=11.3, ly=10.95)
wire([(10.0, 9.9), (12.6, 9.9)], BLK, label='GND', lx=11.3, ly=10.25)
wire([(10.0, 9.2), (12.6, 9.2)], YEL, label='G26 (CH1)', lx=11.3, ly=9.55, lc='#8d6e00')
wire([(10.0, 8.5), (12.6, 8.5)], ORG, ls='--', label='G32 (CH2)', lx=11.3, ly=8.15)
# switch -> J1/J2
wire([(16.8, 9.6), (19.0, 9.6)], RED, label='+5V_BT1', lx=17.9, ly=9.95)
wire([(16.8, 8.9), (19.0, 8.9)], BLK, label='GND', lx=17.9, ly=8.55)
wire([(16.8, 7.9), (17.6, 7.9), (17.6, 5.8), (19.0, 5.8)], RED, ls='--', label='+5V_BT2', lx=17.75, ly=6.95, ha='left')
wire([(16.8, 7.6), (17.3, 7.6), (17.3, 5.1), (19.0, 5.1)], BLK, ls='--')
# J -> receivers (their own USB cables)
wire([(22.0, 9.3), (23.4, 9.3)], BLUE, lw=3.4, label="receiver's USB cable", lx=22.7, ly=11.0)
wire([(22.0, 5.5), (23.4, 5.5)], BLUE, lw=3.4, ls='--')
# Audio
wire([(25.05, 8.0), (25.05, 7.3), (26.85, 7.3), (26.85, 2.2), (19.0, 2.2)], GREEN, lw=2.6,
     label='audio cable → Z906 input (e.g. RCA in)', lx=23.2, ly=1.5)
wire([(25.05, 4.2), (25.05, 3.3), (26.4, 3.3), (26.4, 2.9), (19.0, 2.9)], GREEN, lw=2.0, ls='--')
# Existing Z906 link
wire([(8.0, 7.2), (8.0, 4.0)], GREY, lw=2.2, label='serial + pin 15\n(existing wiring)', lx=8.2, ly=5.6, lc='#616161', ha='left')
wire([(3.9, 2.5), (6.0, 2.5)], GREY, lw=2.2, label='console cable', lx=4.95, ly=2.9, lc='#616161')
wire([(10.0, 2.5), (12.6, 2.5)], GREY, lw=2.2, label='DE-15', lx=11.3, ly=2.9, lc='#616161')

# Legend
items = [(RED, '+5 V'), (BLK, 'GND'), (YEL, 'control G26'), (ORG, 'control G32'), (BLUE, 'USB power cable'),
         (GREEN, 'audio'), (GREY, 'existing Z906 wiring')]
xs = [0.4, 2.6, 5.0, 8.9, 12.8, 17.6, 20.0]
for (c, t), x in zip(items, xs):
    ax.plot([x, x + 0.7], [12.0, 12.0], color=c, lw=3)
    ax.text(x + 0.85, 12.0, t, fontsize=8.5, va='center')
ax.text(0.4, 11.45, 'Dashed = optional second receiver', fontsize=8.5, color='#616161', va='center')

fig.savefig('overview.png', bbox_inches='tight', pad_inches=0.05)
