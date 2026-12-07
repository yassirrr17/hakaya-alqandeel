"""The yellow dot's road over media/city.webp.
Mohammed 2026-12-07: «it needs to follow the road with no sharp edges ... move smoothly».

In:  tools/path_route.json - the route through the alleys (the corner-to-corner line he already saw).
Out: media/path.json - the same route, smoothed (no corners), nudged to the middle of the alley
     where it hugged a wall, a point every 6 px; station p values measured again.
     Also writes a check picture (argument 1, default tools/path_check.jpg).
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent.parent
route = json.loads((HERE / "tools" / "path_route.json").read_text())
P = np.array(route["pts"], float)
STATIONS = [s[:2] for s in route["st"]]

def resample(P, step):
    d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
    t = np.r_[np.arange(0, d[-1], step), d[-1]]
    return np.c_[np.interp(t, d, P[:, 0]), np.interp(t, d, P[:, 1])]

def smooth(P, sigma):
    Q = P.copy()
    for k in (0, 1): Q[:, k] = ndimage.gaussian_filter1d(P[:, k], sigma, mode="nearest")
    Q[0], Q[-1] = P[0], P[-1]
    return Q

P = smooth(resample(P, 3), 20)            # sigma 60 px: the corners become soft curves
# where the line hugged a wall (checked by eye on the full-size picture): move it right, fading in/out
def push(y, y0, y1, dx, fade=120):
    return dx * np.clip((y - (y0 - fade)) / fade, 0, 1) * np.clip(((y1 + fade) - y) / fade, 0, 1)
P[:, 0] += push(P[:, 1], 1680, 2020, 14) + push(P[:, 1], 2420, 2900, 34, 140)
P = smooth(resample(P, 3), 8)
P = resample(P, 6)

cum = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]
st = []
for sx, sy in STATIONS:
    i = int(np.argmin((P[:, 0] - sx) ** 2 + (P[:, 1] - sy) ** 2))
    st.append([sx, sy, round(float(cum[i] / cum[-1]), 3)])
seg = P[::5]
ang = np.unwrap(np.arctan2(*np.diff(seg, axis=0).T[::-1]))
print(f"points {len(P)}  sharpest bend {np.abs(np.diff(ang)).max()*180/np.pi:.1f} deg per 30 px  stations {st}")
for p in (.85, .9, .94):
    i = int(np.searchsorted(cum, p * cum[-1])); print(f"  p {p}: {P[i].round()}")

(HERE / "media" / "path.json").write_text(json.dumps(
    {"pts": [[round(x, 1), round(y, 1)] for x, y in P], "st": st}, separators=(",", ":")))
im = Image.open(HERE / "media" / "city.webp").convert("RGB")
d = ImageDraw.Draw(im)
d.line([tuple(p) for p in P], fill=(255, 200, 0), width=7)
for sx, sy, _ in st: d.ellipse([sx - 18, sy - 18, sx + 18, sy + 18], outline=(255, 80, 80), width=5)
im.thumbnail((900, 1600)); im.save(sys.argv[1] if len(sys.argv) > 1 else HERE / "tools" / "path_check.jpg")
