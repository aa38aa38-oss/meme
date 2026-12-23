"""台股 2026 回顧短片（直式 1080x1920）。
用法: python3 make.py <證交所JSON資料夾> <梗圖資料夾> <字型.otf> <輸出.mp4> [只做某月]
證交所JSON: https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST?date=YYYYMM01&response=json（202511 起）
"""
import os, sys, json, glob, subprocess, tempfile, wave
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BG, RED, GREEN, GOLD, GREY = (17, 19, 27), (239, 68, 68), (34, 197, 94), (255, 209, 72), (150, 156, 172)
WIN = 42                 # 畫面同時顯示的 K 棒數
HOLD = 0.4               # 大事件停頓秒數
INTRO, OUTRO = 2.6, 3.6

# sub 小標 / sec 總秒數 / draw K線動畫秒數 / meme 梗圖 / card 梗圖上方字卡
# ev {日期: (標籤, 自訂大字或 None, 自訂方向 up/down 或 None)}
MONTHS = {
    1: dict(sub='台積電法說助攻，一路創高', sec=5.2, draw=2.0, meme='1A', card='說好的拉回呢？',
            ev={'01/05': ('收盤首度站上3萬點', None, None)}),
    2: dict(sub='馬年開紅盤，記憶體狂飆', sec=5.2, draw=2.0, meme='2B', card='紅包行情，與我無關',
            ev={'02/25': ('收盤站上3萬5', None, None)}),
    3: dict(sub='美伊開戰、油價飆漲', sec=7.0, draw=2.6, meme='3B', card='盤中最想知道的事',
            ev={'03/09': ('外資單日賣超1208億', None, None)}),
    4: dict(sub='停火後大反攻，全年最強月', sec=8.0, draw=2.8, meme='4B', card='3月停損的人，4月都這樣',
            ev={'04/08': ('美伊停火兩週', None, None)}),
    5: dict(sub='4萬點俱樂部成立', sec=5.4, draw=2.2, meme='5A', card='撐過來的都是勇者',
            ev={'05/04': ('收盤首度站上4萬', None, None)}),
    6: dict(sub='摔一跤、創新高、再摔一跤', sec=7.0, draw=2.8, meme='6A', card='一個月，三種心情',
            ev={'06/08': ('費半暴跌逾10%', None, None), '06/26': ('外資賣超1431億', None, None)}),
    7: dict(sub='史上最大跌點，月底又暴力反彈', sec=7.6, draw=3.4, meme='7A', card='好消息，擋不住一台火車',
            ev={'07/17': ('史上最大跌點', None, None), '07/31': ('當時史上最大漲點', None, None)}),
    8: dict(sub='單月大漲3009點', sec=6.0, draw=2.2, meme='8A', card='完美的抄底計畫',
            ev={'08/05': ('收復季線', None, None)}),
    9: dict(sub='Fed升息，台股反而創新高', sec=5.6, draw=2.2, meme='9A', card='教科書沒教的事',
            ev={'09/18': ('升息利空出盡', None, None)}),
    10: dict(sub='距離5萬點，只差31點', sec=7.0, draw=2.8, meme='10A', card='香檳都冰好了',
             ev={'10/06': ('盤中歷史新高', '49,968', 'up'), '10/15': ('外資單日賣超3025億', None, None)}),
    11: dict(sub='黃仁勳請辭，11天後回任', sec=8.0, draw=3.4, meme='11B', card='科學的盡頭是玄學',
             ev={'11/16': ('黃仁勳請辭風暴', None, None), '11/24': ('史上最大漲點', None, None)}),
    12: dict(sub='AI融資疑慮，繞一圈回到4月', sec=6.8, draw=2.6, meme='12A', card='靈魂拷問',
             ev={'12/11': ('AI融資疑慮', None, None), '12/16': ('波段低點', '34,847', 'down')}),
}

data, memes, font, out = sys.argv[1:5]
only = int(sys.argv[5]) if len(sys.argv) > 5 else None
if os.path.exists(memes + '/override.json'):   # 換梗圖版本：{月: {meme, card, ...}}
    for k, v in json.load(open(memes + '/override.json')).items(): MONTHS[int(k)].update(v)
_f = {}
def ft(s): return _f.setdefault(s, ImageFont.truetype(font, s))
num = lambda x: float(x.replace(',', ''))
rows = []   # (年, 月, 'MM/DD', 開, 高, 低, 收)
for g in sorted(glob.glob(data + '/*.json')):
    for r in json.load(open(g)).get('data') or []:
        y, m, d = r[0].split('/')
        rows.append((int(y) + 1911, int(m), f'{m}/{d}', *map(num, r[1:5])))
YR = [i for i, r in enumerate(rows) if r[0] == 2026]
BASE = rows[YR[0] - 1][6]
PEAK, LAST = max(YR, key=lambda i: rows[i][4]), YR[-1]
LOW = min((i for i in YR if i > PEAK), key=lambda i: rows[i][5])
chg = lambda i: rows[i][6] - rows[i - 1][6]
ease = lambda t: 1 - (1 - min(max(t, 0), 1)) ** 3
def back(t):
    t = min(max(t, 0), 1) - 1
    return 1 + 2.7 * t ** 3 + 1.7 * t ** 2
def text(d, xy, s, size, fill='white', anchor='mm', sw=0):
    d.text(xy, s, font=ft(max(1, int(size))), fill=fill, anchor=anchor, stroke_width=sw, stroke_fill=BG)
def footer(d):
    text(d, (W // 2, 1590), '資料：臺灣證券交易所　僅供回顧，非投資建議', 26, (110, 116, 134))


class Month:
    def __init__(s, m):
        s.m, s.c = m, MONTHS[m]
        s.sec = s.c['sec']
        s.idx = [i for i in YR if rows[i][1] == m]
        s.a, s.b, s.ev = s.idx[0], s.idx[-1], s.c['ev']
        assert set(s.ev) <= {rows[i][2] for i in s.idx}, f'{m}月事件日期不是交易日'
        s.step = (s.c['draw'] - HOLD * len(s.ev)) / len(s.idx)
        s.start, t = {}, 0.4
        for i in s.idx:
            s.start[i] = t
            t += s.step + (HOLD if rows[i][2] in s.ev else 0)
        s.tdraw, s.tmeme = t, t + 0.3
        names, cards = ([x] if isinstance(x, str) else x for x in (s.c['meme'], s.c['card']))
        s.shows, each = [], (s.sec - s.tmeme) / len(names)   # 一個月可依序放多張：[(出現時間, 圖, 字卡)]
        for n, (name, card) in enumerate(zip(names, cards, strict=True)):
            im = Image.open(f'{memes}/{name}.jpg').convert('RGB')
            k = min(860 / im.width, 800 / im.height)
            s.shows.append((s.tmeme + n * each, im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS), card))

    def up(s, i): return {'up': True, 'down': False, None: chg(i) > 0}[s.ev[rows[i][2]][2]]

    def frame(s, t):
        im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
        a, idx, step = s.a, s.idx, s.step
        cur, p = a - 1, 1.0
        for i in idx:
            if t >= s.start[i]: cur, p = i, min((t - s.start[i]) / step, 1)
        r = rows[cur]
        price = r[3] + (r[6] - r[3]) * p
        now = (price / rows[a - 1][6] - 1) * 100
        for k in range(12):   # 進度條
            x = 70 + k * 79
            d.rounded_rectangle((x, 172, x + 70, 180), 4, fill=GOLD if k + 1 <= s.m else (48, 52, 66))
        text(d, (70, 270), f'{s.m}月', 150 * (0.6 + 0.4 * back(t / 0.3)), 'white', 'lm')
        text(d, (1010, 238), f'{now:+.1f}%', 92, RED if now >= 0 else GREEN, 'rm')
        text(d, (1010, 318), f'{price:,.0f} 點', 48, GREY, 'rm')
        text(d, (70, 392), s.c['sub'], 44, GOLD, 'lm')
        if s.b == LAST: text(d, (1010, 392), f'截至 {rows[LAST][2]}', 30, GREY, 'rm')
        top, bot, x0, x1 = 470, 1430, 50, 1030
        left = max(0.0, cur + p - WIN)
        vis = [(i, rows[i]) for i in range(max(0, int(cur + p) - WIN), cur + 1)]
        hi = max(v[4] if i < cur else max(v[3], price) for i, v in vis)
        lo = min(v[5] if i < cur else min(v[3], price) for i, v in vis)
        pad = (hi - lo) * 0.2; hi, lo = hi + pad, lo - pad
        Y = lambda v: bot - (v - lo) / (hi - lo) * (bot - top)
        cw = (x1 - x0) / (WIN + 3)
        X = lambda i: x0 + (i - left + 0.5) * cw
        g = next(g for g in (500, 1000, 2000, 5000, 10000) if (hi - lo) / g <= 7)
        for v in range(int(lo // g + 1) * g, int(hi) + 1, g):
            d.line((x0, Y(v), x1, Y(v)), fill=(42, 46, 60), width=2)
            text(d, (x0 + 4, Y(v) - 16), f'{v:,}', 24, (100, 106, 124), 'lm')
        for i, v in vis:
            live = i == cur and p < 1
            o, c = v[3], price if live else v[6]
            h, l = (max(o, c), min(o, c)) if live else (v[4], v[5])
            f = RED if c >= o else GREEN
            if i < a: f = tuple(int(m * .45 + n * .55) for m, n in zip(f, BG))
            x = X(i)
            if x < x0: continue
            d.line((x, Y(h), x, Y(l)), fill=f, width=4)
            yt, yb = sorted((Y(o), Y(c)))
            d.rectangle((x - cw * .36, yt, x + cw * .36, max(yb, yt + 3)), fill=f)
        shake, placed = 0, []
        for i in reversed(idx):
            if rows[i][2] not in s.ev or t < s.start[i] + step or t >= s.tmeme: continue   # 梗圖出現後收起標籤
            e, up = t - s.start[i] - step, s.up(i)
            lab, big, _ = s.ev[rows[i][2]]
            big = big or f'{int(chg(i)):+,} 點'
            z = max(.05, back(e / 0.18))
            if e < 0.35 and abs(chg(i)) > 1400: shake = 26 * (1 - e / 0.35)
            sz, ls = 72 * z, 36 * z
            half = max(ft(max(1, int(sz))).getlength(big), ft(max(1, int(ls))).getlength(lab)) / 2
            cx = min(max(X(i) - (0 if up else 40), x0 + half), x1 - half)
            if any(u == up and abs(c - cx) < h2 + half + 12 for u, c, h2 in placed): continue   # 同側重疊時只留最新
            placed.append((up, cx, half))
            near = [v for j, v in vis if abs(X(j) - cx) < half + cw]   # 標籤避開附近 K 棒
            cy = min(Y(v[4]) for v in near) - 112 if up else max(Y(v[5]) for v in near) + 60
            text(d, (cx, cy), big, sz, RED if up else GREEN, 'mm', 8)
            text(d, (cx, cy + 62), lab, ls, 'white', 'mm', 6)
        if t >= s.tmeme:
            at, pic, card = [x for x in s.shows if t >= x[0]][-1]
            z = max(0.02, back((t - at) / 0.25))
            # 梗圖連同字卡直接蓋在 K 線圖上，K 線圖大小不變
            m = pic if abs(z - 1) < .003 else pic.resize((max(1, int(pic.width * z)), max(1, int(pic.height * z))))
            cx, cy = W // 2, 1000
            x, y = cx - m.width // 2, cy - m.height // 2
            d.rectangle((x - 10, y - 10, x + m.width + 10, y + m.height + 10), fill='white')
            tw, cb = ft(48).getlength(card) * z / 2 + 28, y - 10
            d.rounded_rectangle((cx - tw, cb - 78 * z, cx + tw, cb + 1), 14, fill=GOLD)
            d.text((cx, cb - 39 * z), card, font=ft(max(1, int(48 * z))), fill=BG, anchor='mm')
            im.paste(m, (x, y))
        footer(d)
        if shake:
            n = int(t * FPS)
            im = im.transform(im.size, Image.AFFINE, (1, 0, shake * (-1) ** n, 0, 1, shake * .6 * (-1) ** (n // 2)), fillcolor=BG)
        return im

    def sounds(s):
        for i in s.idx:
            yield s.start[i], 'tick+' if rows[i][6] >= rows[i][3] else 'tick-'
            if rows[i][2] in s.ev: yield s.start[i] + s.step, 'up' if s.up(i) else 'boom'
        for x in s.shows: yield x[0], 'pop'


def yearline(d, frac, top, bot, marks):
    n = max(2, int(len(YR) * frac)); v = YR[:n]
    hi, lo = rows[PEAK][4], min(BASE, min(rows[i][5] for i in YR))
    X = lambda i: 70 + (i - YR[0]) / (len(YR) - 1) * 940
    Y = lambda p: bot - (p - lo) / (hi - lo) * (bot - top)
    d.line((70, Y(BASE), 1010, Y(BASE)), fill=(60, 66, 84), width=3)
    pts = [(X(i), Y(rows[i][6])) for i in v]
    d.line(pts, fill=RED, width=8, joint='curve')
    x, y = pts[-1]; d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=GOLD)
    if marks:
        for i, k, dy in ((PEAK, 4, -78), (LOW, 5, 42)):
            if i <= v[-1]:
                text(d, (min(X(i), 900), Y(rows[i][k]) + dy), f'{int(rows[i][k]):,}', 52, RED if k == 4 else GREEN, 'mm', 6)
                text(d, (min(X(i), 900), Y(rows[i][k]) + dy + 44), rows[i][2], 30, GREY, 'mm', 6)

class Intro:
    sec = INTRO
    def frame(s, t):
        im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
        text(d, (W // 2, 400), '2026', 230, GOLD)
        text(d, (W // 2, 590), '台股有多瘋？', 116)
        yearline(d, ease(t / 1.9), 800, 1330, False)
        text(d, (W // 2, 1460), '用 12 張梗圖看完這一年', 52, GREY)
        footer(d); return im
    def sounds(s): yield 0.05, 'up'; yield 1.9, 'pop'

class Outro:
    sec = OUTRO
    def frame(s, t):
        im = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(im)
        ytd = (rows[LAST][6] / BASE - 1) * 100
        yearline(d, ease(t / 1.4), 420, 900, True)
        text(d, (W // 2, 1080), f'今年以來（截至 {rows[LAST][2]}）', 44, GREY)
        text(d, (W // 2, 1200), f'{ytd * ease(t / 1.4):+.1f}%', 170, RED)
        footer(d); return im
    def sounds(s): yield 0.1, 'up'; yield 1.4, 'pop'


SR = 44100
def snd(k, rng=np.random.default_rng(1)):
    tt = lambda n: np.arange(int(n * SR)) / SR
    if k[:4] == 'tick':
        x = tt(.05); return .10 * np.sin(2 * np.pi * (900 if k[4] == '+' else 520) * x) * np.exp(-x * 90)
    if k == 'boom':
        x = tt(.7); return (.8 * np.sin(2 * np.pi * (45 * x + 9 * (1 - np.exp(-x * 12)))) + .25 * rng.normal(size=len(x)) * np.exp(-x * 14)) * np.exp(-x * 5)
    if k == 'pop':
        x = tt(.16); return .4 * np.sin(2 * np.pi * (300 * x + 1800 * x ** 2)) * np.exp(-x * 16)
    w = np.zeros(int(.6 * SR)); y = tt(.35)
    for j, f in enumerate((523, 659, 784, 1047)):
        o = int(j * .07 * SR); w[o:o + len(y)] += .17 * np.sin(2 * np.pi * f * y) * np.exp(-y * 9)
    return w

SEG = [Month(only)] if only else [Intro()] + [Month(m) for m in range(1, 13)] + [Outro()]
PLAN = [(k, n / FPS) for k, s in enumerate(SEG) for n in range(round(s.sec * FPS))]
def render(j): return SEG[PLAN[j][0]].frame(PLAN[j][1]).tobytes()

if __name__ == '__main__':
    au, off = np.zeros(int(len(PLAN) / FPS * SR)), 0.0
    for s in SEG:
        for at, k in s.sounds():
            o = int((off + at) * SR); w = snd(k)[:max(0, len(au) - o)]; au[o:o + len(w)] += w
        if not only: print(f'{off:6.1f}s', type(s).__name__, getattr(s, 'm', ''))
        off += round(s.sec * FPS) / FPS
    wav = tempfile.mktemp('.wav'); w = wave.open(wav, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(au, -1, 1) * 32000).astype('<i2').tobytes()); w.close()
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                           '-i', '-', '-i', wav, '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                           '-c:a', 'aac', '-b:a', '160k', '-movflags', '+faststart', out], stdin=subprocess.PIPE)
    with Pool() as P:
        for b in P.imap(render, range(len(PLAN)), chunksize=4): ff.stdin.write(b)
    ff.stdin.close(); assert ff.wait() == 0
    print(f'完成 {off:.1f}s')
