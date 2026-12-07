"""make_assets.py - turns Mohammed's pictures (Desktop\\MAKE_THESE_TELL_YOUR_STORY) into the light web files of the v4 page.
His files are only read, never changed. Run again any time: python landing/v4/tools/make_assets.py
"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

SRC = r"C:\Users\mohammed\Desktop\MAKE_THESE_TELL_YOUR_STORY"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "media")
os.makedirs(OUT, exist_ok=True)
src = lambda n: os.path.join(SRC, n)
out = lambda n: os.path.join(OUT, n)


def webp(im, name, q=78, w=None):
    if w and im.width != w:
        im = im.resize((w, round(im.height * w / im.width)), Image.LANCZOS)
    im.save(out(name), "WEBP", quality=q, method=6)
    print(f"{name:26s} {im.size} {os.path.getsize(out(name))//1024} KB")
    return im


def cut_flat(rgb, tol, seeds_from_border=True):
    """alpha = 0 where the colour is the flat background AND touches the border; soft 1.5 px edge"""
    a = np.asarray(rgb, dtype=np.int16)
    bg = np.median(np.concatenate([a[:6].reshape(-1, 3), a[-6:].reshape(-1, 3), a[:, :6].reshape(-1, 3), a[:, -6:].reshape(-1, 3)]), axis=0)
    near = np.abs(a - bg).max(axis=2) <= tol
    lab, _ = ndimage.label(near)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bgm = np.isin(lab, list(border))
    bgm = ndimage.binary_opening(bgm, iterations=1)
    alpha = np.where(bgm, 0, 255).astype(np.uint8)
    al = Image.fromarray(alpha).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    im = rgb.convert("RGBA"); im.putalpha(al)
    return im


# ---------- 1. the hero: 4 poses cut out, same crop for all ----------
POSES = {"base": "P03_hero_base", "point": "P11_pointing", "hands": "P12_open_hands", "nod": "P13_nod"}
cut = {k: cut_flat(Image.open(src(v + ".png.jpg")).convert("RGB"), 14) for k, v in POSES.items()}
boxes = [np.array(c.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()) for c in cut.values()]
x0 = min(b[0] for b in boxes) - 8; y0 = min(b[1] for b in boxes) - 8
x1 = max(b[2] for b in boxes) + 8; y1 = 2752
x0, y0 = max(0, x0), max(0, y0); x1 = min(1536, x1)
BOX = (int(x0), int(y0), int(x1), int(y1))
SCALE = 0.5
for k, c in cut.items():
    webp(c.crop(BOX), f"hero_{k}.webp", q=80, w=round((BOX[2] - BOX[0]) * SCALE))

# ---------- 2. mouth and eyes patches (the faces of P03-P12 are in the same place) ----------
def patch(name, box, fname, rx_pad=0.0):
    im = Image.open(src(name + ".png.jpg")).convert("RGB").crop(box)
    w, h = im.size
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.sqrt(((xx - w / 2) / (w / 2)) ** 2 + ((yy - h / 2) / (h / 2)) ** 2)
    al = np.clip((1 - d) / 0.28, 0, 1) * 255
    rgba = im.convert("RGBA"); rgba.putalpha(Image.fromarray(al.astype(np.uint8)))
    webp(rgba, fname, q=85, w=round(w * SCALE))

MOUTH = (640, 745, 900, 945)
EYES = (585, 590, 975, 715)
for k, n in {"B": "P04_mouth_B", "C": "P05_mouth_C", "D": "P06_mouth_D", "E": "P07_mouth_E", "F": "P08_mouth_F", "G": "P09_mouth_G"}.items():
    patch(n, MOUTH, f"mouth_{k}.webp")
patch("P10_eyes_closed", EYES, "eyes_closed.webp")

rel = lambda b: {"x": (b[0] - BOX[0]) / (BOX[2] - BOX[0]), "y": (b[1] - BOX[1]) / (BOX[3] - BOX[1]),
                 "w": (b[2] - b[0]) / (BOX[2] - BOX[0]), "h": (b[3] - b[1]) / (BOX[3] - BOX[1])}
rig = {"box": BOX, "aspect": (BOX[2] - BOX[0]) / (BOX[3] - BOX[1]), "mouth": rel(MOUTH), "eyes": rel(EYES)}

# ---------- 3. backgrounds ----------
webp(Image.open(src("P01_alley_tall.png.jpg")).convert("RGB"), "alley_tall.webp", q=72, w=1000)
webp(Image.open(src("P02_alley_wide.png.jpg")).convert("RGB"), "alley_wide.webp", q=72, w=1920)
webp(Image.open(src("P15_city_tall.png.jpg")).convert("RGB"), "city.webp", q=72, w=1300)
webp(Image.open(src("P18_room_tall.png.jpg")).convert("RGB"), "room_tall.webp", q=74, w=1000)
webp(Image.open(src("P19_room_wide.png.jpg")).convert("RGB"), "room_wide.webp", q=74, w=1920)

# ---------- 4. the lantern, off and on, cut from black and made the same size ----------
def lantern(path, fname):
    im = Image.open(path).convert("RGB")
    c = cut_flat(im, 22)
    c = c.crop(c.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox())
    return webp(c, fname, q=86, w=240)
off = lantern(src("P14_lantern_unlit.png.jpg"), "lantern_off.webp")
on = lantern(src("REF_3_lantern_lit.jpg"), "lantern_on.webp")
rig["lantern_aspect"] = off.width / off.height

json.dump(rig, open(out("rig.json"), "w"), indent=1)
print(json.dumps(rig))
