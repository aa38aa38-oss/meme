"""台股 2026 月份短片。用法: python3 make.py <月> <證交所JSON資料夾> <梗圖.jpg> <字型.otf> <輸出.mp4>"""
import sys, json, glob, subprocess, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BG, RED, GREEN, GOLD, GREY = (17, 19, 27), (239, 68, 68), (34, 197, 94), (255, 209, 72), (150, 156, 172)
WIN = 42                       # 畫面同時顯示的 K 棒數
DRAW, HOLD = 3.4, 0.45         # K 線動畫秒數、大事件停頓秒數

# 每月: 小標、總秒數、{日期: 標籤}、梗圖上方字卡
MONTHS = {
    7: dict(sub='史上最大跌點，月底又暴力反彈', sec=8.0,
            ev={'07/17': '史上最大跌點', '07/31': '當時史上最大漲點'},
            card='好消息，擋不住一台火車'),
}

month, data, meme, font, out = int(sys.argv[1]), *sys.argv[2:6]
cfg = MONTHS[month]
_f = {}
def ft(s):
    return _f.setdefault(s, ImageFont.truetype(font, s))

num = lambda x: float(x.replace(',', ''))
rows = []
for g in sorted(glob.glob(data + '/*.json')):
    for r in json.load(open(g)).get('data') or []:
        y, m, d = r[0].split('/')
        rows.append((int(y) + 1911, int(m), f'{m}/{d}', *map(num, r[1:5])))
idx = [i for i, r in enumerate(rows) if r[:2] == (2026, month)]
a, b = idx[0], idx[-1]
chg = lambda i: rows[i][6] - rows[i - 1][6]
pct = (rows[b][6] / rows[a - 1][6] - 1) * 100

ease = lambda t: 1 - (1 - min(max(t, 0), 1)) ** 3
def back(t):
    t = min(max(t, 0), 1) - 1
    return 1 + 2.7 * t ** 3 + 1.7 * t ** 2

# 時間軸: 每根 K 棒開始的秒數，大事件後停頓
T0, step = 0.5, (DRAW - HOLD * len(cfg['ev'])) / len(idx)
start, t = {}, T0
for i in idx:
    start[i] = t
    t += step + (HOLD if rows[i][2] in cfg['ev'] else 0)
tdraw = t
tmeme = tdraw + 0.35
meme_im = Image.open(meme).convert('RGB')
k = min(880 / meme_im.width, 620 / meme_im.height)
meme_im = meme_im.resize((round(meme_im.width * k), round(meme_im.height * k)), Image.LANCZOS)

def text(d, xy, s, size, fill='white', anchor='mm', sw=0):
    d.text(xy, s, font=ft(size), fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=BG)

def frame(t):
    im = Image.new('RGB', (W, H), BG)
    d = ImageDraw.Draw(im)
    # 目前畫到哪一根
    cur, p = a, 0.0
    for i in idx:
        if t >= start[i]:
            cur, p = i, min((t - start[i]) / step, 1)
    if t < T0:
        cur, p = a - 1, 1.0
    r = rows[cur]
    price = r[3] + (r[6] - r[3]) * p
    base = rows[a - 1][6]
    now = (price / base - 1) * 100
    col = RED if now >= 0 else GREEN
    # 標題
    s = back(t / 0.35)
    text(d, (70, 270), f'{month}月', max(1, int(150 * s)), 'white', 'lm')
    text(d, (1010, 238), f'{now:+.1f}%', 92, col, 'rm')
    text(d, (1010, 318), f'{price:,.0f} 點', 48, GREY, 'rm')
    text(d, (70, 392), cfg['sub'], 44, GOLD, 'lm')
    # K 線區: 梗圖出現前收縮
    q = ease((t - tdraw) / 0.35)
    top, bot = 470, 1430 - (1430 - 790) * q
    x0, x1 = 50, 1030
    pos = cur + p
    lo_i = max(0, int(pos) - WIN)
    left = max(0.0, pos - WIN)
    vis = [(i, rows[i]) for i in range(lo_i, cur + 1)]
    hi = max(v[4] if i < cur else max(v[3], price) for i, v in vis)
    lo = min(v[5] if i < cur else min(v[3], price) for i, v in vis)
    pad = (hi - lo) * (0.2 + 0.22 * q)
    hi, lo = hi + pad, lo - pad
    Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
    cw = (x1 - x0) / (WIN + 3)
    X = lambda i: x0 + (i - left + 0.5) * cw
    g = 1000 if hi - lo < 7000 else 2000
    for v in range(int(lo // g + 1) * g, int(hi) + 1, g):
        d.line((x0, Y(v), x1, Y(v)), fill=(42, 46, 60), width=2)
        text(d, (x0 + 4, Y(v) - 16), f'{v:,}', 24, (100, 106, 124), 'lm')
    for i, v in vis:
        live = i == cur
        o, c = v[3], price if live else v[6]
        h = v[4] if not live or p >= 1 else max(o, c)
        l = v[5] if not live or p >= 1 else min(o, c)
        f = RED if c >= o else GREEN
        if i < a:
            f = tuple(int(x * .45 + y * .55) for x, y in zip(f, BG))
        x = X(i)
        if x < x0: continue
        d.line((x, Y(h), x, Y(l)), fill=f, width=4)
        yt, yb = sorted((Y(o), Y(c)))
        d.rectangle((x - cw * .36, yt, x + cw * .36, max(yb, yt + 3)), fill=f)
    # 大事件標籤
    shake = 0
    for i in idx:
        if rows[i][2] not in cfg['ev'] or t < start[i] + step: continue
        e = t - start[i] - step
        up = chg(i) > 0
        f = RED if up else GREEN
        z = back(e / 0.2)
        if e < 0.4: shake = 26 * (1 - e / 0.4)
        big = f'{int(chg(i)):+,} 點'
        size = max(1, int((72 - 24 * q) * z))
        lab = max(1, int((36 - 8 * q) * z))
        half = max(ft(size).getlength(big), ft(lab).getlength(cfg['ev'][rows[i][2]])) / 2
        cx = min(max(X(i) - (0 if up else 40), x0 + half), x1 - half)
        near = [v for j, v in vis if abs(X(j) - cx) < half + cw]   # 標籤避開附近所有 K 棒
        cy = min(Y(v[4]) for v in near) - (112 - 38 * q) if up else max(Y(v[5]) for v in near) + (60 - 18 * q)
        text(d, (cx, cy), big, size, f, 'mm', 8)
        text(d, (cx, cy + (62 - 20 * q)), cfg['ev'][rows[i][2]], lab, 'white', 'mm', 6)
    # 梗圖
    if t >= tmeme:
        z = max(0.02, back((t - tmeme) / 0.3))
        text(d, (W // 2, 860), cfg['card'], 46, 'white')
        m = meme_im if abs(z - 1) < .003 else meme_im.resize((max(1, int(meme_im.width * z)), max(1, int(meme_im.height * z))))
        cx, cy = W // 2, 915 + meme_im.height // 2
        d.rectangle((cx - m.width // 2 - 8, cy - m.height // 2 - 8, cx + m.width // 2 + 8, cy + m.height // 2 + 8), fill='white')
        im.paste(m, (cx - m.width // 2, cy - m.height // 2))
    text(d, (W // 2, 1590), '資料：臺灣證券交易所　僅供回顧，非投資建議', 26, (110, 116, 134))
    if shake:
        n = int(t * FPS)
        im = im.transform(im.size, Image.AFFINE, (1, 0, shake * (-1) ** n, 0, 1, shake * .6 * (-1) ** (n // 2)), fillcolor=BG)
    return im

def audio(path):
    sr = 44100
    au, rng = np.zeros(int(cfg['sec'] * sr)), np.random.default_rng(1)
    def add(at, w):
        s = int(at * sr); w = w[:len(au) - s]; au[s:s + len(w)] += w
    tt = lambda n: np.arange(int(n * sr)) / sr
    for i in idx:
        x = tt(.05); add(start[i], .12 * np.sin(2 * np.pi * (900 if rows[i][6] >= rows[i][3] else 520) * x) * np.exp(-x * 90))
        if rows[i][2] in cfg['ev']:
            x = tt(.7)
            if chg(i) < 0:
                add(start[i] + step, (.8 * np.sin(2 * np.pi * (45 * x + 9 * (1 - np.exp(-x * 12)))) + .25 * rng.normal(size=len(x)) * np.exp(-x * 14)) * np.exp(-x * 5))
            else:
                for j, f in enumerate((523, 659, 784, 1047)):
                    y = tt(.35); add(start[i] + step + j * .07, .2 * np.sin(2 * np.pi * f * y) * np.exp(-y * 9))
    x = tt(.16); add(tmeme, .45 * np.sin(2 * np.pi * (300 * x + 1800 * x ** 2)) * np.exp(-x * 16))
    w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
    w.writeframes((np.clip(au, -1, 1) * 32000).astype('<i2').tobytes()); w.close()

if __name__ == '__main__':
    wav = tempfile.mktemp('.wav'); audio(wav)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-i', wav, '-c:v', 'libx264', '-crf', '18', '-preset', 'fast', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    for n in range(int(cfg['sec'] * FPS)):
        ff.stdin.write(frame(n / FPS).tobytes())
    ff.stdin.close()
    assert ff.wait() == 0
    print(f'{month}月 {pct:+.2f}% 梗圖出現於 {tmeme:.2f}s')
