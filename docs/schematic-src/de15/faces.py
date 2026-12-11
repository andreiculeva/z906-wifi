import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Polygon, Circle

COL = {1: '#5c7fa3', 2: '#5c7fa3', 3: '#212121', 4: '#5c7fa3', 5: '#5c7fa3', 6: '#212121', 7: '#9e9e9e',
       8: '#7b1fa2', 9: '#9e9e9e', 10: '#9e9e9e', 11: '#c62828', 12: '#ef6c00', 13: '#f9a825', 14: '#e0e0e0',
       15: '#00838f'}

def pin_xy(p, mirrored):
    row = (p - 1) // 5
    col = (p - 1) % 5
    x = col + (0.5 if row == 1 else 0.0)
    if mirrored:
        x = 4.5 - x if row == 1 else 4 - x
        x += 0.5 if row != 1 else -0.0
    y = 2 - row
    return x, y

def face(ax, x0, title, sub, female):
    shell = Polygon([(x0 - 1.2, 2.75), (x0 + 5.7, 2.75), (x0 + 5.3, -0.75), (x0 - 0.8, -0.75)],
                    closed=True, fc='#cfd8dc', ec='#455a64', lw=2.2)
    ax.add_patch(shell)
    inner = Polygon([(x0 - 0.85, 2.45), (x0 + 5.35, 2.45), (x0 + 5.0, -0.45), (x0 - 0.5, -0.45)],
                    closed=True, fc='#eceff1' if female else '#37474f', ec='#455a64', lw=1.2)
    ax.add_patch(inner)
    for p in range(1, 16):
        row = (p - 1) // 5
        col = (p - 1) % 5
        x = col + (0.5 if row == 1 else 0.0)
        if female:
            x = 4.5 - x  # exact mirror image of the male face
        x += x0
        y = 2 - row
        c = COL[p]
        if female:
            ax.add_patch(Circle((x, y), 0.3, fc='#263238', ec=c, lw=3.2))
        else:
            ax.add_patch(Circle((x, y), 0.3, fc=c, ec='white', lw=1.2))
        ax.text(x, y - 0.0, str(p), ha='center', va='center', fontsize=8.5, weight='bold',
                color='white' if (female or p not in (13, 14)) else '#212121')
    ax.text(x0 + 2.25, 3.35, title, ha='center', fontsize=12, weight='bold')
    ax.text(x0 + 2.25, -1.35, sub, ha='center', va='top', fontsize=9, color='#455a64')

fig, ax = plt.subplots(figsize=(13, 4.4), dpi=300)
ax.set_xlim(-2, 24.5); ax.set_ylim(-3, 4); ax.axis('off'); ax.set_aspect('equal')
face(ax, 0, 'MALE  (pins) — front view', 'looking at the pins\n(the side that plugs into the subwoofer)', False)
face(ax, 9.5, 'FEMALE  (holes) — front view', 'looking into the holes\n(the side the console cable plugs into)', True)

# legend
items = [('#212121', 'GND (3, 6)'), ('#c62828', '3.3 V (11)'), ('#ef6c00', 'serial 12 → ESP32'),
         ('#f9a825', 'serial 13 → ESP32'), ('#00838f', 'pin 15 → ESP32'), ('#7b1fa2', 'amp presence (8)'),
         ('#5c7fa3', 'audio (1, 2, 4, 5)'), ('#9e9e9e', 'other, pass through'), ('#e0e0e0', '14: not connected')]
for i, (c, t) in enumerate(items):
    y = 3.2 - i * 0.62
    ax.add_patch(Circle((19.0, y), 0.2, fc=c, ec='#455a64', lw=0.8))
    ax.text(19.45, y, t, va='center', fontsize=9.5)
fig.savefig('faces.png', bbox_inches='tight', pad_inches=0.05)
