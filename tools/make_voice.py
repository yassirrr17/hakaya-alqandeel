"""make_voice.py - cuts landing/v4/voice/voice.mp3 (one Gemini request, never changed) into the 4 lines of the page,
and writes the mouth shape of every 40 ms (lip sync, measured from the sound itself) into media/voice.json.
Mouth letters = Mohammed's pictures: X closed (P03), B teeth «ss» (P04), C «eh» (P05), D «aah» (P06), E «oh» (P07), F «oo» (P08), G «ff» (P09).
"""
import json, os, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V = os.path.join(HERE, "..", "voice")
OUT = os.path.join(HERE, "..", "media")
SR, HOP = 16000, 0.04

words = json.load(open(os.path.join(V, "words.json"), encoding="utf-8"))
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(V, "voice.mp3"), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                     capture_output=True, check=True).stdout
x = np.frombuffer(raw, np.float32)
total = len(x) / SR

# what is really said (checked with the speech model): Gemini said «أهلا وسهلا فيك» -> the words on screen follow the voice
SHOW = {"l2_welcome": "أهلا وسهلا فيك! هاد مكانك، احكي فيه شو ما بدك. يمكن حكايتك تعلّم حدا، ويمكن ترتاح لما تحكيها. وإذا اخترناها، منرسمها حلقة من حكايا القنديل."}


def visemes(seg):
    """per 40 ms: loudness (how open), hiss (teeth), and where the vowel energy sits (round «و» vs open «آ» vs «ي»)"""
    win = int(SR * HOP)
    n = int(len(seg) / win)
    fr = np.fft.rfftfreq(win, 1 / SR)
    b1 = (fr > 250) & (fr < 1100)
    b2 = (fr > 900) & (fr < 3000)
    F = []
    for i in range(n):
        f = seg[i * win:(i + 1) * win]
        sp = np.abs(np.fft.rfft(f * np.hanning(win))) ** 2
        e = sp.sum() + 1e-12
        F.append((10 * np.log10(np.mean(f ** 2) + 1e-12), sp[fr > 3500].sum() / e,
                  (sp[b1] * fr[b1]).sum() / (sp[b1].sum() + 1e-12), (sp[b2] * fr[b2]).sum() / (sp[b2].sum() + 1e-12)))
    F = np.array(F)
    top = np.percentile(F[:, 0], 97)
    L = np.clip((F[:, 0] - (top - 28)) / 28, 0, 1)
    vo = (L > 0.2) & (F[:, 1] < 0.3)
    f1lo, f1hi = np.percentile(F[vo, 2], [35, 60]) if vo.any() else (0, 0)
    f2lo = np.percentile(F[vo, 3], 25) if vo.any() else 0
    out = []
    for (d, hf, c1, c2), l in zip(F, L):
        if l < 0.26:
            m = "X"
        elif hf > 0.3:
            m = "B" if l > 0.45 else "G"
        elif c2 < f2lo and c1 < f1lo:
            m = "E" if l > 0.6 else "F"
        elif l > 0.5 and c1 > f1lo:
            m = "D"
        else:
            m = "C"
        out.append(m)
    for i in range(1, len(out) - 1):
        if out[i] != out[i - 1] and out[i] != out[i + 1]:
            out[i] = out[i - 1]
    return "".join(out)


lines = words["lines"]
res = {}
for i, ln in enumerate(lines):
    a = max(0.0, ln["words"][0]["start"] - 0.06)
    nxt = lines[i + 1]["words"][0]["start"] - 0.06 if i + 1 < len(lines) else total
    b = min(nxt, ln["words"][-1]["end"] + 0.35)
    key = ln["key"].split("_")[0]
    mp3 = os.path.join(OUT, f"voice_{key}.mp3")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", os.path.join(V, "voice.mp3"),
                    "-af", "afade=t=out:st=%.3f:d=0.12" % (b - a - 0.12), "-ac", "1", "-b:a", "64k", mp3], check=True)
    seg = x[int(a * SR):int(b * SR)]
    res[key] = {"text": SHOW.get(ln["key"], ln["text"]), "dur": round(b - a, 3), "fps": 1 / HOP,
                "words": [[w["word"], round(w["start"] - a, 2), round(w["end"] - a, 2)] for w in ln["words"]],
                "v": visemes(seg)}
    print(key, f"{a:.2f}-{b:.2f}", os.path.getsize(mp3) // 1024, "KB", res[key]["v"][:60])
json.dump(res, open(os.path.join(OUT, "voice.json"), "w", encoding="utf-8"), ensure_ascii=False)
