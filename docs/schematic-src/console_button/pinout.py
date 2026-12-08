"""PC817 top view pinout drawing."""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyBboxPatch, Rectangle

fig, ax = plt.subplots(figsize=(4.6, 3.0), dpi=300)
ax.set_xlim(0, 10); ax.set_ylim(0, 6.6); ax.axis('off')
ax.add_patch(FancyBboxPatch((3.0, 1.2), 4.0, 4.2, boxstyle='round,pad=0.05', fc='#f5f5f5', ec='#212121', lw=1.6))
ax.add_patch(Circle((3.7, 4.7), 0.28, fc='#212121'))
ax.text(5.0, 3.3, 'PC817\n(top view)', ha='center', va='center', fontsize=10)
pins = [(1, 'anode  ← from pin 14 / R1', 4.3, 'left', '#2e7d32'),
        (2, 'cathode → console GND', 2.3, 'left', '#212121'),
        (4, 'collector → pad A (≈3.3 V)', 4.3, 'right', '#ef6c00'),
        (3, 'emitter → pad B (0 V)', 2.3, 'right', '#1565c0')]
for n, label, y, side, col in pins:
    x0 = 2.3 if side == 'left' else 7.0
    ax.add_patch(Rectangle((x0, y - 0.2), 0.7, 0.4, fc='#bdbdbd', ec='#212121'))
    ax.text(x0 + 0.35 if side == 'left' else x0 + 0.35, y + 0.55, str(n), ha='center', fontsize=9, fontweight='bold')
    if side == 'left':
        ax.text(2.1, y, label, ha='right', va='center', fontsize=7.6, color=col)
    else:
        ax.text(7.9, y, label, ha='left', va='center', fontsize=7.6, color=col)
ax.text(5.0, 0.6, 'dot / notch marks pin 1', ha='center', fontsize=8, color='#555555')
fig.savefig('pc817_pinout.png', bbox_inches='tight', pad_inches=0.05)
