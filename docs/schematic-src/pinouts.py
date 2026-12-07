import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Polygon, Circle

fig, ax = plt.subplots(figsize=(13.5, 4.0), dpi=300)
ax.set_xlim(0, 34); ax.set_ylim(0, 10); ax.axis('off')

def to92(x0, title, pins, note):
    # flat face toward viewer, leads down
    ax.add_patch(Polygon([(x0, 5), (x0 + 3, 5), (x0 + 3, 7.6), (x0 + 1.5, 8.6), (x0, 7.6)], closed=True,
                         fc='#263238', ec='#263238'))
    ax.text(x0 + 1.5, 6.4, 'flat\nface', color='white', ha='center', va='center', fontsize=8)
    for i, p in enumerate(pins):
        x = x0 + 0.5 + i
        ax.plot([x, x], [5, 2.6], color='#9e9e9e', lw=3)
        ax.text(x, 2.0, p, ha='center', va='center', fontsize=12, weight='bold')
    ax.text(x0 + 1.5, 9.4, title, ha='center', fontsize=11, weight='bold')
    ax.text(x0 + 1.5, 0.9, note, ha='center', fontsize=8.5, color='#455a64')

def sot23(x0):
    ax.add_patch(Rectangle((x0, 4.6), 3.0, 2.6, fc='#263238'))
    ax.text(x0 + 1.5, 5.9, 'A1 / marking\n(top view)', color='white', ha='center', va='center', fontsize=7.5)
    for x, y, lbl in [(x0 + 0.6, 4.6, '1  G'), (x0 + 2.4, 4.6, '2  S')]:
        ax.add_patch(Rectangle((x - 0.25, y - 1.0), 0.5, 1.0, fc='#9e9e9e'))
        ax.text(x, y - 1.6, lbl, ha='center', fontsize=11, weight='bold')
    ax.add_patch(Rectangle((x0 + 1.25, 7.2), 0.5, 1.0, fc='#9e9e9e'))
    ax.text(x0 + 1.5, 8.6, '3  D', ha='center', fontsize=11, weight='bold')
    ax.text(x0 + 1.5, 9.4, 'AO3401A  (SOT-23)', ha='center', fontsize=11, weight='bold')
    ax.text(x0 + 1.5, 0.9, 'solder onto a SOT-23→DIP adapter', ha='center', fontsize=8.5, color='#455a64')

def to220(x0):
    ax.add_patch(Rectangle((x0, 6.6), 3.0, 1.6, fc='#b0bec5', ec='#78909c'))
    ax.add_patch(Circle((x0 + 1.5, 7.4), 0.35, fc='white', ec='#78909c'))
    ax.add_patch(Rectangle((x0, 4.4), 3.0, 2.2, fc='#263238'))
    ax.text(x0 + 1.5, 5.5, 'printed side', color='white', ha='center', va='center', fontsize=8)
    for i, p in enumerate(['G', 'D', 'S']):
        x = x0 + 0.5 + i
        ax.plot([x, x], [4.4, 2.6], color='#9e9e9e', lw=3)
        ax.text(x, 2.0, p, ha='center', fontsize=12, weight='bold')
    ax.text(x0 + 1.5, 9.4, 'NDP6020P  (TO-220)', ha='center', fontsize=11, weight='bold')
    ax.text(x0 + 1.5, 0.9, 'metal tab = Drain', ha='center', fontsize=8.5, color='#455a64')

def cap(x0):
    ax.add_patch(FancyBboxPatch((x0, 4.4), 2.4, 4.0, boxstyle='round,pad=0,rounding_size=0.3', fc='#1e3a5f'))
    ax.add_patch(Rectangle((x0 + 1.7, 4.4), 0.5, 4.0, fc='#cfd8dc'))
    ax.text(x0 + 1.95, 6.4, '−\n−\n−', ha='center', va='center', fontsize=9, weight='bold')
    ax.plot([x0 + 0.6, x0 + 0.6], [4.4, 1.9], color='#9e9e9e', lw=3)
    ax.plot([x0 + 1.9, x0 + 1.9], [4.4, 2.8], color='#9e9e9e', lw=3)
    ax.text(x0 + 0.6, 1.3, '+ long', ha='center', fontsize=10, weight='bold')
    ax.text(x0 + 1.9, 2.2, '− short', ha='center', fontsize=10, weight='bold')
    ax.text(x0 + 1.2, 9.4, 'C1  470 µF', ha='center', fontsize=11, weight='bold')
    ax.text(x0 + 1.2, 0.4, 'stripe side = −', ha='center', fontsize=8.5, color='#455a64')

to92(0.5, 'BC547', ['C', 'B', 'E'], 'collector – base – emitter')
to92(7.0, '2N3904', ['E', 'B', 'C'], 'reversed vs BC547!')
sot23(13.5)
to220(20.5)
cap(28.0)
fig.savefig('pinouts.png', bbox_inches='tight', pad_inches=0.05)
