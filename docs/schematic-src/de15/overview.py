import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

fig, ax = plt.subplots(figsize=(14, 4.6), dpi=300)
ax.set_xlim(0, 28); ax.set_ylim(0, 9.2); ax.axis('off')

def box(x, y, w, h, title, sub='', fc='#f5f7fa', ec='#37474f', dashed=False, tsize=11):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.02,rounding_size=0.25', fc=fc, ec=ec,
                                lw=1.7, ls='--' if dashed else '-'))
    ax.text(x + w / 2, y + h / 2 + (0.32 if sub else 0), title, ha='center', va='center', fontsize=tsize,
            weight='bold')
    if sub:
        ax.text(x + w / 2, y + h / 2 - 0.45, sub, ha='center', va='center', fontsize=8.5, color='#455a64')

def line(pts, c, lw=2.6, ls='-'):
    xs, ys = zip(*pts)
    ax.plot(xs, ys, color=c, lw=lw, ls=ls, solid_capstyle='round')

# enclosure
ax.add_patch(FancyBboxPatch((6.0, 1.0), 14.4, 6.9, boxstyle='round,pad=0.02,rounding_size=0.4',
                            fc='#fffdf6', ec='#f57f17', lw=1.6, ls='--'))
ax.text(6.4, 7.45, 'Adapter box (optional enclosure)', ha='left', fontsize=10, color='#e65100', weight='bold')

box(0.3, 3.0, 4.2, 2.6, 'Z906 subwoofer', 'female DE-15 socket\n("console" port)', fc='#eceff1')
box(6.6, 3.0, 2.8, 2.6, 'MALE', 'DE-15\nbreakout', fc='#e3f2fd')
box(16.8, 3.0, 2.8, 2.6, 'FEMALE', 'DE-15\nbreakout', fc='#e3f2fd')
box(10.9, 4.2, 4.4, 2.6, 'Atom Lite', 'serial relay\n+ power control', fc='#fff8e1', ec='#f57f17')
box(21.6, 3.0, 2.6, 2.6, 'console\ncable', 'male plug', fc='#eceff1', tsize=10)
box(25.3, 3.0, 2.5, 2.6, 'Z906\nconsole', '', fc='#eceff1', tsize=10)
box(10.9, 1.3, 4.4, 1.9, 'Bluetooth switch board', 'optional · 5V, GND, G23 from Atom', dashed=True, tsize=9.5)

# sub <-> male : plug
line([(4.5, 4.3), (6.6, 4.3)], '#37474f', lw=6)
ax.text(5.55, 4.75, 'plugs in', ha='center', fontsize=8.5, color='#37474f')
# male <-> female straight through (pins 1-11)
line([(9.4, 3.4), (16.8, 3.4)], '#607d8b', lw=4.5)
ax.text(13.1, 2.95 + 0.85, '', ha='center')
ax.text(13.1, 3.62, '', fontsize=8)
# label under straight-through bundle
ax.text(13.1, 3.62, 'pins 1–11 straight through', ha='center', fontsize=8.5, color='#455a64')
# Atom links
line([(9.4, 5.3), (10.9, 5.3)], '#ef6c00', lw=2.6)
line([(9.4, 4.95), (10.9, 4.95)], '#00838f', lw=2.6)
ax.text(10.15, 5.65, '12·13·15·GND', ha='center', fontsize=8, color='#bf360c')
line([(15.3, 5.3), (16.8, 5.3)], '#ef6c00', lw=2.6)
line([(15.3, 4.95), (16.8, 4.95)], '#00838f', lw=2.6)
ax.text(16.05, 5.65, '12·13·15', ha='center', fontsize=8, color='#bf360c')
# female <- console cable
line([(19.6, 4.3), (21.6, 4.3)], '#37474f', lw=6)
ax.text(20.6, 4.75, 'plugs in', ha='center', fontsize=8.5, color='#37474f')
line([(24.2, 4.3), (25.3, 4.3)], '#37474f', lw=3)
# power
ax.annotate('', xy=(13.1, 6.8), xytext=(13.1, 8.9), arrowprops=dict(arrowstyle='-|>', lw=2.6, color='#c62828'))
ax.text(13.4, 8.55, 'USB-C: 5 V / 2 A phone charger', fontsize=9, color='#c62828', va='center')
fig.savefig('overview.png', bbox_inches='tight', pad_inches=0.05)
