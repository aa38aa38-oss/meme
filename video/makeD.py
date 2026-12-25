"""台股回顧短片 D 版（看盤 App＋手寫＋報紙頭條，約 68 秒）。
用法: cd <素材資料夾> && python3 makeD.py <輸出.mp4>
素材資料夾需有: twD/（證交所 JSON，202511 起） memesC/（梗圖） bf/（巴菲特照片 066、048） out/
  font/: b.otf=Noto Sans TC Black, ui.ttf=NotoSansTC[wght], serif.ttf=NotoSerifTC[wght], hand.ttf=Iansui（後三個在 google/fonts）
剪接點對齊環境變數 BPM（預設 110）；另輸出 out/D_fx.wav（音效）與 out/D_timing.json，再用 mix_music.py 混入配樂。數字說法與資料不符時會直接停止。
"""
import sys, os
SRC=os.path.join(os.path.dirname(os.path.abspath(__file__)),'make.py')
OUT=sys.argv[1]; sys.argv=['x','twD','memesC','font/b.otf',OUT]
src=open(SRC).read().split("SEG = [Month(only)]")[0]
exec(src)

from functools import lru_cache
import math
K=(0,0,0); UP,DN,FL=(255,51,51),(0,200,83),(235,235,235)
PEN=(255,236,64); DIM=(140,140,140)
ytd=(rows[LAST][6]/BASE-1)*100
@lru_cache(None)
def ui(s,w=500):
    f=ImageFont.truetype('font/ui.ttf',s); f.set_variation_by_axes([w]); return f
hf=lru_cache(None)(lambda s:ImageFont.truetype('font/hand.ttf',s))
def U(d,xy,s,size,c=FL,an='lm',w=500): d.text(xy,s,font=ui(size,w),fill=c,anchor=an)
def hand(im,xy,s,size,c=PEN,rot=3):                         # 手寫註記（xy = 中心）
    f=hf(size); x0,y0,x1,y1=f.getbbox(s,stroke_width=8); t=Image.new('RGBA',(x1-x0+20,y1-y0+20)); ImageDraw.Draw(t).text((10-x0,10-y0),s,font=f,fill=c+(255,),stroke_width=2,stroke_fill=c+(255,))
    bg=Image.new('RGBA',t.size); ImageDraw.Draw(bg).text((10-x0,10-y0),s,font=f,fill=(0,0,0,255),stroke_width=8,stroke_fill=(0,0,0,255)); bg.alpha_composite(t)
    bg=bg.rotate(rot,expand=True,resample=Image.BICUBIC)
    x=min(max(int(xy[0]-bg.width/2),16),W-16-bg.width); im.paste(bg,(x,int(xy[1]-bg.height/2)),bg)
def scribble(d,x,y,rx,ry,p,c=PEN,seed=0):                   # 手畫圈：畫超過一圈、不閉合
    n=max(2,int(60*min(p,1))); pts=[]
    for k in range(n):
        a=-2.2+k/60*2*math.pi*1.14; r=1+.05*math.sin(3*a+seed)+.09*k/60
        pts.append((x+rx*r*math.cos(a),y+ry*r*math.sin(a)))
    d.line(pts,fill=c,width=9,joint='curve')
    for q in (pts[0],pts[-1]): d.ellipse((q[0]-4,q[1]-4,q[0]+4,q[1]+4),fill=c)
def label(im,xy,s,size,rot=0,inv=False):                    # IG 內建文字標籤的樣子
    f=ui(size,700); w=int(f.getlength(s))+36; h=int(size*1.42); t=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(t)
    d.rounded_rectangle((0,0,w-1,h-1),8,fill=(0,0,0,255) if inv else (255,255,255,255)); d.text((18,h/2),s,font=f,fill=(255,255,255) if inv else (0,0,0),anchor='lm')
    t=t.rotate(rot,expand=True,resample=Image.BICUBIC); im.paste(t,(int(xy[0]),int(xy[1])),t)
def load(p,w): a=Image.open(p).convert('RGBA'); return a.resize((w,round(a.height*w/a.width)),Image.LANCZOS)
def stick(im,pic,cx,cy,rot,u):                              # 啪一聲貼上：由大到小 4 格，不彈跳
    z=1+.28*max(0,1-u/.12); m=pic.resize((int(pic.width*z),int(pic.height*z)),Image.BILINEAR) if z>1.001 else pic
    m=m.rotate(rot,expand=True,resample=Image.BICUBIC); im.paste(m,(int(cx-m.width/2),int(cy-m.height/2)),m)
def shake(im,a,t):
    if a<1: return im
    n=int(t*FPS); return im.transform(im.size,Image.AFFINE,(1,0,a*(-1)**n,0,1,a*.7*(-1)**(n//2)),fillcolor=K)
def foot(d): U(d,(40,1580),'資料：臺灣證券交易所　僅供回顧，非投資建議',30,DIM)
MA=lambda i,n:sum(rows[j][6] for j in range(i-n+1,i+1))/n if i>=n-1 else None

def app(cur,p,win):
    """看盤 App 畫面：黑底、虛線格、均線、右側價格軸。回傳 (圖, X, Y)"""
    im=Image.new('RGB',(W,H),K); d=ImageDraw.Draw(im); r=rows[cur]; pv=rows[cur-1][6]
    px=r[3]+(r[6]-r[3])*p; df=px-pv; c=UP if df>=0 else DN
    U(d,(40,150),'加權指數',46,FL,'lm',500); U(d,(40+ui(46).getlength('加權指數')+18,154),f'TSE　2026/{r[2]}',32,DIM)
    U(d,(36,252),f'{px:,.2f}',116,c,'lm',600)
    U(d,(1040,224),f"{'▲' if df>=0 else '▼'}{abs(df):,.2f}",46,c,'rm',500); U(d,(1040,284),f'{df/pv*100:+.2f}%',46,c,'rm',500)
    hi_,lo_=(r[4],r[5]) if p>=1 else (max(r[3],px),min(r[3],px))
    for k,(n,v) in enumerate((('開',r[3]),('高',hi_),('低',lo_),('收',px))):
        x=40+k*252; U(d,(x,366),n,32,DIM); U(d,(x+42,366),f'{v:,.0f}',36,UP if v>=pv else DN)
    x=40
    for n,cc in ((5,(255,255,255)),(20,(255,170,0)),(60,(200,110,255))):
        m=MA(cur,n)
        if m: s=f'MA{n} {m:,.0f}'; U(d,(x,432),s,30,cc); x+=ui(30).getlength(s)+34
    d.line((0,470,W,470),fill=(50,50,50),width=2)
    x0,x1,top,bot=16,918,490,1470; left=max(0.,cur+p-win); vis=[i for i in range(max(0,int(cur+p)-win),cur+1)]
    hi=max(rows[i][4] if i<cur else hi_ for i in vis); lo=min(rows[i][5] if i<cur else lo_ for i in vis); pad=(hi-lo)*.13; hi+=pad; lo-=pad
    Y=lambda v:bot-(v-lo)/(hi-lo)*(bot-top); cw=(x1-x0)/(win+1.5); X=lambda i:x0+(i-left+.5)*cw
    g=next(g for g in (500,1000,2000,5000,10000) if (hi-lo)/g<=7)
    for v in range(int(lo//g+1)*g,int(hi)+1,g):
        for q in range(0,x1,16): d.line((q,Y(v),q+6,Y(v)),fill=(62,62,62),width=2)
        U(d,(1064,Y(v)),f'{v:,}',32,(190,190,190),'rm')
    for i in vis:
        if i and rows[i][1]!=rows[i-1][1] and X(i)>30:
            if win<100 or rows[i][1]%2:
                for q in range(top,bot,16): d.line((X(i),q,X(i),q+6),fill=(62,62,62),width=2)
                U(d,(X(i),1502),f'{rows[i][1]}月' if win>100 else rows[i][2],30,DIM,'mm')
    d.line((0,bot+4,W,bot+4),fill=(50,50,50),width=2)
    for i in vis:
        v=rows[i]; o,cl=v[3],px if i==cur else v[6]; h,l=(hi_,lo_) if i==cur else (v[4],v[5]); f=UP if cl>=o else DN; x=X(i)
        if x<x0: continue
        d.line((x,Y(h),x,Y(l)),fill=f,width=3 if win<100 else 2); a_,b_=sorted((Y(o),Y(cl))); d.rectangle((x-cw*.38,a_,x+cw*.38,max(b_,a_+2)),fill=f)
    for n,cc in ((60,(200,110,255)),(20,(255,170,0)),(5,(255,255,255))):
        pts=[(X(i),Y(MA(i,n))) for i in vis if X(i)>=x0 and MA(i,n) and i<cur+(p>=1)]
        pts=[q for q in pts if top<q[1]<bot]
        if len(pts)>1: d.line(pts,fill=cc,width=3,joint='curve')
    y=Y(px); d.rectangle((926,y-24,W,y+24),fill=c); U(d,(1064,y),f'{px:,.0f}',34,(255,255,255),'rm',600)
    foot(d); return im,X,Y


from PIL import ImageFilter
@lru_cache(None)
def sf(s,w=900):
    f=ImageFont.truetype('font/serif.ttf',s); f.set_variation_by_axes([w]); return f
def warp(img,quad):                                          # 紙面四角 → 畫面四角
    w,h=img.size; A=[];B=[]
    for (x,y),(u,v) in zip(quad,((0,0),(w,0),(w,h),(0,h))):
        A+=[[x,y,1,0,0,0,-u*x,-u*y],[0,0,0,x,y,1,-v*x,-v*y]]; B+=[u,v]
    return img.transform((W,H),Image.PERSPECTIVE,np.linalg.solve(np.array(A,float),np.array(B,float)),Image.BICUBIC)
INKC=(24,22,20)
class Paper:
    """報紙頭條：真數據＋半色調新聞照。只有報名和圖說是玩笑。"""
    PW,PH=1200,1560
    def __init__(s,h1,h2,items,date,capt,photo):
        rng=np.random.default_rng(5); PW,PH=s.PW,s.PH
        im=Image.fromarray(np.clip(rng.normal(0,3.2,(PH,PW,1))+np.array([238,234,222]),0,255).astype('uint8')); d=ImageDraw.Draw(im)
        d.text((60,46),'梗圖日報',font=sf(92),fill=INKC); y,m,dd=2026,*date.split('/')
        d.text((PW-60,72),f'{y}年{int(m)}月{int(dd)}日',font=sf(34,600),fill=INKC,anchor='ra'); d.text((PW-60,120),'股市版',font=sf(34,600),fill=INKC,anchor='ra')
        d.line((60,186,PW-60,186),fill=INKC,width=8); d.line((60,200,PW-60,200),fill=INKC,width=2); s.base=im.copy()
        s.h1,s.h2=h1,h2; s.y1,s.y2=205,470
        f=sf(next(z for z in range(250,90,-2) if max(sf(z).getlength(h1),sf(z).getlength(h2))<=1050))
        d.text((52,s.y1),s.h1,font=f,fill=INKC); d.text((52,s.y2),s.h2,font=f,fill=INKC)
        l=d.textbbox((52,s.y2),s.h2,font=f); s.hl=(l[0]-14,l[1]+30,l[2]+18,l[3]+12)
        d.line((60,802,PW-60,802),fill=INKC,width=3)
        # 新聞照（半色調網點）
        pw,ph=700,438; g=photo(pw,ph)
        yy_,xx_=np.mgrid[0:ph,0:pw]; c_=2*np.pi/8.5/math.sqrt(2); scr=.5+.25*(np.cos((xx_+yy_)*c_)+np.cos((xx_-yy_)*c_))
        pic=Image.fromarray((np.clip((g*1.0-scr)*4+.5,0,1)*255).astype('uint8'))
        im.paste(INKC,(60,830),Image.eval(pic,lambda v:255-v)); d.rectangle((60,830,60+pw,830+ph),outline=INKC,width=2)
        d.text((60,830+ph+14),capt,font=sf(32,600),fill=(70,66,60))
        x=800; yy=826
        for t in items:
            d.multiline_text((x,yy),t,font=sf(48,800),fill=INKC,spacing=2); yy+=132
            for k in range(2): d.rectangle((x,yy+k*17,x+(340 if k<1 else 210),yy+k*17+7),fill=(150,146,138))
            yy+=48
        for c in range(3):
            for k in range(9): d.rectangle((60+c*368,1366+k*20,60+c*368+(340 if (k+c)%4 else 250),1373+k*20),fill=(160,156,148))
        s.full=im; s.bg=None
        wall=Image.new('RGB',(W,H)); t=im.resize((620,806))
        for r in range(-1,3):
            for c in range(-1,3): wall.paste(t,(c*640-90*(r%2),r*826-150))
        s.wall=Image.eval(wall.filter(ImageFilter.GaussianBlur(9)),lambda v:int(v*.30))
    def frame(s,t):
        p=s.base.copy(); 
        for k,y0 in enumerate((205,470)):                    # 標題一排排印出來
            u=min(max((t+.10-k*.18)/.14,0),1); yh=int((265 if k==0 else 328)*u)
            if yh: p.paste(s.full.crop((0,y0,s.PW,y0+yh)),(0,y0))
        u=min(max((t-.30)/.30,0),1); yh=int((s.PH-798)*u)
        if yh: p.paste(s.full.crop((0,798,s.PW,798+yh)),(0,798))
        u=ease((t-.85)/.40) if t>.85 else 0
        if u>0:                                              # 螢光筆
            x0,y0,x1,y1=s.hl; x1=x0+(x1-x0)*u; m=Image.new('RGB',p.size,'white'); ImageDraw.Draw(m).polygon([(x0,y0+12),(x1-10,y0),(x1+16,(y0+y1)/2),(x1-4,y1-8),(x0+10,y1)],fill=(255,238,60)); from PIL import ImageChops; p=ImageChops.multiply(p,m)
        z=ease(t/1.6); mix=lambda a,b:[(p0+(p1-p0)*z,q0+(q1-q0)*z) for (p0,q0),(p1,q1) in zip(a,b)]
        quad=mix([(200,470),(850,400),(890,1330),(215,1370)],[(62,290),(1012,196),(1058,1500),(84,1546)])
        im=s.wall.copy(); sh=Image.new('L',(W,H)); ImageDraw.Draw(sh).polygon([(x+18,y+30) for x,y in quad],fill=170); im.paste((0,0,0),(0,0),sh.resize((270,480)).filter(ImageFilter.GaussianBlur(6)).resize((W,H)))
        im.paste(warp(p,quad),(0,0),warp(Image.new('L',p.size,255),quad)); return im
def plunge(i):                                               # 報紙用的走勢圖：到第 i 天為止
    def f(pw,ph):
        g=Image.new('L',(pw,ph),255); d=ImageDraw.Draw(g); v=[rows[j][6] for j in range(i-32,i+1)]; hi,lo=max(v),min(v)
        pts=[(24+k*(pw-60)/32,40+(hi-c)/(hi-lo)*(ph-90)) for k,c in enumerate(v)]
        d.polygon(pts+[(pts[-1][0],ph),(pts[0][0],ph)],fill=185); d.line(pts,fill=0,width=11,joint='curve'); return np.asarray(g)/255
    return f
IX={(rows[i][1],rows[i][2]):i for i in YR}; at=lambda d:IX[(int(d[:2]),d)]
mchg=lambda m:[rows[max(i for i in YR if rows[i][1]==m)][6],rows[min(i for i in YR if rows[i][1]==m)-1][6]]
def news(d,h1):                                              # 大事頭條：數字全部由證交所資料算出
    i=at(d); c=chg(i); w='漲' if c>0 else '跌'
    return (h1,f'台股{w}{abs(int(c)):,}點',(f'收盤\n{int(rows[i][6]):,}點',f'單日{w}幅\n{abs(c)/rows[i-1][6]*100:.1f}%',f'前一日收盤\n{int(rows[i-1][6]):,}點'),d,'圖／台股近期走勢',plunge(i))
class Hook:
    """頭條一張張甩上桌，最後手寫一句。"""
    sec=4.0; GAP=.72
    def __init__(s):
        ps=[Paper(*news(d,h)) for d,h in (('03/09','美伊開戰後'),('04/08','美伊停火'),('09/18','Fed升息'),('11/16','黃仁勳請辭後'))]
        s.wall=ps[0].wall; s.pap=[]
        for p,rot in zip(ps,(4,-4,3,-3)):
            im=p.full.copy(); x0,y0,x1,y1=p.hl; m=Image.new('RGB',im.size,'white'); from PIL import ImageChops
            ImageDraw.Draw(m).polygon([(x0,y0+12),(x1-10,y0),(x1+16,(y0+y1)/2),(x1-4,y1-8),(x0+10,y1)],fill=(255,238,60))
            im=ImageChops.multiply(im,m).convert('RGBA').resize((940,1222),Image.LANCZOS); s.pap.append(im.rotate(rot,Image.BICUBIC,expand=True))
        s.pile=[s.wall]
        for p in s.pap: s.pile.append(s.put(s.pile[-1],p,1))
    def put(s,bg,p,u):                                       # u:0→1 由大到小落桌
        im=bg.copy(); k=1+.35*(1-u)**2; q=p if u>=1 else p.resize((int(p.width*k),int(p.height*k)),Image.BILINEAR)
        x,y=(W-q.width)//2,int(890-q.height/2-260*(1-u)); al=q.getchannel('A').resize((q.width//4,q.height//4)); pad=Image.new('L',(W//4,H//4)); off=5+int(24*(1-u)); pad.paste(al,(x//4+off//2,y//4+off))
        im.paste((0,0,0),(0,0),pad.filter(ImageFilter.GaussianBlur(5)).point(lambda v:int(v*.6)).resize((W,H))); im.paste(q,(x,y),q); return im
    def frame(s,t):
        k=min(int(t/s.GAP),3); u=t-k*s.GAP; e=4*s.GAP
        if t>=e:
            im=Image.eval(s.pile[4],lambda v:int(v*.32)); d=t-e
            hand(im,(540,800),'全都發生在',130,(255,255,255),4); 
            if d>=.22: hand(im,(540,1000),'2026年',250,PEN,4)
            return im
        q=1 if k==0 else min(u/.13,1); im=s.put(s.pile[k],s.pap[k],q)
        return shake(im,14*max(0,1-(u-.13)/.15) if u>=.13 and k else 0,t)
    def sounds(s):
        for k in range(4): yield k*s.GAP+(.1 if k else 0),'stamp'; 
        yield 4*s.GAP,'pen'; yield 4*s.GAP+.22,'thud'
def zoom(im,z):
    w,h=W/z,H/z; return im.resize((W,H),Image.BILINEAR,box=((W-w)/2,(H-h)/2,(W+w)/2,(H+h)/2))


def handL(im,x,y,t,size,c=PEN,rot=3): hand(im,(x+hf(size).getlength(t)/2+10,y),t,size,c,rot)
BIG={'首度站上4萬點':(462,1290,132)}                          # 要放大強調的手寫字：中心 x、y、字級
class Mo:
    """segs=[(起,迄,畫到哪天)]  notes=[(日期,字,收起時間)]  shows=[(起,迄,方式,圖,標籤,角度)]"""
    def __init__(s,m,sec,sub,segs,notes,shows,low=False):
        s.m,s.sec,s.sub,s.low=m,sec,sub,low; s.idx=[i for i in YR if rows[i][1]==m]; s.st,s.sp={},{}; k=0
        for a,b,d in segs:
            e=len(s.idx)-1 if d is None else s.idx.index(at(d)); n=e-k+1
            for q in range(k,e+1): s.st[s.idx[q]]=a+(q-k)*(b-a)/n; s.sp[s.idx[q]]=(b-a)/n
            k=e+1
        assert k==len(s.idx),f'{m}月 K 線沒畫完'
        s.notes=[(at(d),t,u,s.st[at(d)]+s.sp[at(d)]) for d,t,u in notes]
        s.shows=[(a,b,how,Paper(*p) if how=='paper' else s.fit(p),lab,rot) for a,b,how,p,lab,rot in shows]
        assert all(a<b<=sec+1e-6 for a,b,*_ in s.shows)
    def fit(s,n):
        a=Image.open(f'memesC/{n}.jpg').convert('RGBA'); k=min(930/a.width,980/a.height); return a.resize((round(a.width*k),round(a.height*k)),Image.LANCZOS)
    def frame(s,t):
        for a,b,how,p,lab,rot in s.shows:
            if how=='paper' and a<=t<b: return p.frame(t-a)
        cur=max([i for i in s.idx if t>=s.st[i]],default=s.idx[0]); p=min(max((t-s.st[cur])/s.sp[cur],0),1); im,X,Y=app(cur,p,42); d=ImageDraw.Draw(im); sh=0
        y=1290 if s.low else 560
        if not any(a<=t<b for a,b,*_ in s.shows): handL(im,30,y,f'{s.m}月',120,PEN,4); s.sub and handL(im,34,y+108,s.sub,58,(255,255,255),2)
        for k,(i,tx,until,c) in enumerate(s.notes):
            e=t-c
            if e<0 or t>=until: continue
            r=rows[i]; up=chg(i)>0; yo,yc=Y(r[3]),Y(r[6]); scribble(d,X(i),(yo+yc)/2,44,abs(yo-yc)/2+36,e/.18,seed=k*2)
            if abs(chg(i))>1400 and e<.45: sh=max(sh,abs(chg(i))/50*(1-e/.45))
            if e>=.12 and tx in BIG: x,y_,z=BIG[tx]; hand(im,(x,y_),tx,round(z*(1+.25*max(0,1-(e-.12)/.12))),PEN,3)
            elif e>=.12:
                w=hf(78).getlength(tx); x=X(i)-w/2-60 if X(i)>540 else X(i)+w/2+60; x=min(max(x,w/2+30),900-w/2)
                yy=min(yo,yc)-90 if up else max(yo,yc)+80; yy=max(yy,770) if not s.low and x-w/2<max(hf(58).getlength(s.sub),230)+70 else yy; hand(im,(x,min(max(yy,540),1420)),tx,78,PEN,4 if up else -3)
        im=shake(im,sh,t)
        for a,b,how,pic,lab,rot in s.shows:
            if how=='paper' or not a<=t<b: continue
            u=t-a; cy=1035
            if how=='slam':
                q=min(u/.12,1); stick(im,pic,545,cy-1500*(1-q*q),rot,1); im=shake(im,44*max(0,1-(u-.12)/.35) if u>=.12 else 0,t)
            else: stick(im,pic,545,cy,rot,u)
            if lab and u>=.2: label(im,(46,max(cy-pic.height/2-84,440)),lab,60,-rot*.5)
        return im
    def sounds(s):
        yield .0,'pen'
        for i in s.idx: yield s.st[i],'tick+' if rows[i][6]>=rows[i][3] else 'tick-'
        for i,_,_,c in s.notes: yield c,'boom' if chg(i)<-1400 else 'pen'
        for a,b,how,*_ in s.shows:
            if how=='slam': yield a+.1,'thud'
            elif how=='paper': yield a,'stamp'; yield a+.14,'stamp'; yield a+.85,'pen'
            else: yield a,'pop'

class End:
    """懷念段落：12 月畫面暗下 → 暖光桌面 → 兩張沖印照片依序放上 → 手寫道謝 → 淡出。"""
    sec=12.0; CR=(255,236,205)
    def __init__(s):
        yy,xx=np.mgrid[0:H//4,0:W//4]; g=np.exp(-(((xx-W/8)/210)**2+((yy-190)/250)**2)); g=.16+.84*g
        n=np.random.default_rng(9).normal(0,1.2,g.shape)[...,None]; s.bg=Image.fromarray(np.clip(g[...,None]*np.array([92,58,34])+n,0,255).astype('uint8')).resize((W,H),Image.BICUBIC)
        s.a=s.print_('bf/066.jpg',(60,10,700,470),'一輩子喝可樂、抱好股',-2.5); s.b=s.print_('bf/048.jpg',(142,0,750,376),'華倫・巴菲特　1930–2026',2)
        s.prev=None
    def print_(s,f,box,cap,rot):                              # 沖印照片：暖調、白邊、手寫圖說
        p=Image.open(f).convert('RGB').crop(box); w=700; p=p.resize((w,round(p.height*w/p.width)),Image.LANCZOS)
        x=np.asarray(p).astype(float); l=x@[.3,.59,.11]; x=.74*x+.26*l[...,None]*np.array([1.10,.98,.80]); x=x*np.array([1.05,.99,.86])+np.array([10,6,0])
        c=Image.new('RGB',(w+56,p.height+28+112),(247,240,226)); c.paste(Image.fromarray(np.clip(x,0,255).astype('uint8')),(28,28))
        ImageDraw.Draw(c).text((c.width//2,p.height+28+56),cap,font=hf(56),fill=(74,52,38),anchor='mm'); return c.convert('RGBA').rotate(rot,Image.BICUBIC,expand=True)
    def lay(s,im,p,cy,u,grow):                                # 淡入＋輕輕放下
        if u<=0: return im
        e=ease(u); k=(1.05-.05*e)*(1+grow); q=p.resize((round(p.width*k),round(p.height*k)),Image.BICUBIC); al=q.getchannel('A').point(lambda v:int(v*e)); x,y=(W-q.width)//2,round(cy-q.height/2)
        sm=Image.new('L',(W//4,H//4)); sm.paste(al.resize((q.width//4,q.height//4)),(x//4+3,y//4+7)); im.paste((14,7,3),(0,0),sm.filter(ImageFilter.GaussianBlur(8)).point(lambda v:int(v*.7)).resize((W,H))); im.paste(q.convert('RGB'),(x,y),al); return im
    def frame(s,t):
        im=s.bg.copy(); im=s.lay(im,s.a,490,(t-.9)/1.1,.02*min(1,t/s.sec)); im=s.lay(im,s.b,1105,(t-3.6)/1.1,.02*min(1,t/s.sec))
        if t>5.6:                                             # 一筆一筆寫出來
            o=im.copy(); z=Image.new('L',(1000,260)); ImageDraw.Draw(z).text((500,130),'謝謝你，股神',font=hf(136),fill=255,anchor='mm',stroke_width=1); z=z.rotate(3,Image.BICUBIC); o.paste((22,12,6),(44,1375),z.filter(ImageFilter.GaussianBlur(7))); o.paste(s.CR,(40,1368),z); u=min((t-5.6)/1.3,1); m=Image.new('L',(W,H)); x=int(120+860*u); ImageDraw.Draw(m).rectangle((0,1380,x,1620),fill=255); im=Image.composite(o,im,m.filter(ImageFilter.BoxBlur(14)) if u<1 else Image.new('L',(W,H),255))
        U(ImageDraw.Draw(im),(40,1640),f'截至 {rows[LAST][2]}　資料：臺灣證券交易所　非投資建議',28,(120,92,70))
        if t<1.3:
            if s.prev is None: s.prev=SEG[-2].frame(SEG[-2].sec-.01)
            im=Image.blend(s.prev,im,ease(t/1.3))
        f=min(1,(s.sec-t)/1.6); return im if f>=1 else Image.eval(im,lambda v:int(v*max(f,0)**.8))
    def sounds(s): yield 5.6,'pen'; yield 6.1,'pen'

_snd=snd
def snd(k,rng=np.random.default_rng(2)):
    tt=lambda n:np.arange(int(n*SR))/SR
    if k=='thud':
        x=tt(.45); return (.85*np.sin(2*np.pi*(55*x+6*(1-np.exp(-x*25))))+.35*rng.normal(size=len(x))*np.exp(-x*40))*np.exp(-x*9)
    if k=='whoosh':
        x=tt(.35); n=np.convolve(rng.normal(size=len(x)),np.ones(12)/12,'same'); return .55*n*np.sin(np.pi*x/.35)**2
    if k=='stamp':
        x=tt(.12); return (.5*rng.normal(size=len(x))*np.exp(-x*70)+.6*np.sin(2*np.pi*120*x)*np.exp(-x*35))
    if k=='pen':
        x=tt(.22); n=rng.normal(size=len(x)); return .16*np.diff(n,prepend=0)*(.6+.4*np.sin(2*np.pi*14*x))*np.sin(np.pi*x/.22)
    if k=='sad':                                     # 洩氣小號
        o=[]
        for f,l in ((311,.28),(294,.28),(277,.28),(262,.95)):
            x=tt(l); ph=2*np.pi*f*np.cumsum(1+(.012*np.sin(2*np.pi*6*x) if l>.5 else 0*x))/SR
            o.append(sum(np.sin(ph*h)/h for h in (1,2,3,4))*.17*np.minimum(1,np.minimum(x/.02,(l-x)/.05)))
        return np.concatenate(o)
    return _snd(k)
c16=at('11/16'); m0=rows[min(i for i in YR if rows[i][1]==11)-1][6]
SEG=[Hook(),
 Mo(1,3.0,'一路創高',[(.1,1.1,None)],[('01/05','站上3萬點',1.4)],[(1.4,3.0,'stick','1A','台股首度站上3萬點',-2)]),
 Mo(2,3.0,'馬年開紅盤',[(.1,1.0,None)],[('02/25','站上3萬5',1.3)],[(1.3,3.0,'stick','U2','封關前，大家都這樣說',2)]),
 Mo(3,4.0,'美伊開戰、油價飆',[(.1,1.4,None)],[('03/09','外資狂賣1,208億',1.7)],[(1.7,4.0,'stick','I3','美伊戰爭，油價飆漲',-2.5)]),
 Mo(4,4.5,'停火後大反攻',[(.1,1.7,None)],[('04/08','美伊停火！',2.0)],[(2.0,4.5,'stick','P4','全年最強月，我不在場',2)]),
 Mo(5,4.6,'',[(.1,1.3,None)],[('05/04','首度站上4萬點',2.1)],[(2.1,4.6,'stick','T3c','3月的抄底機會，他給的',-2)]),
 Mo(6,4.0,'摔、新高、再摔',[(.1,1.4,None)],[('06/08','費半暴跌逾10%',1.7)],[(1.7,4.0,'stick','KD6','韓國散戶，瘋搶槓桿ETF',2)]),
 Mo(7,6.5,'大跌，又大漲',[(.1,1.3,'07/17'),(2.8,3.6,None)],[('07/17','史上最大跌點',2.8),('07/31',f"一天漲回{int(chg(at('07/31'))):,}點",4.1)],[(4.1,6.5,'stick','KP','同一週的韓國股市',2.5)],low=True),
 Mo(8,3.0,'單月漲3,009點',[(.1,1.1,None)],[],[(1.2,3.0,'stick','S8','我怎麼就沒買？',-2)]),
 Mo(9,3.5,'Fed升息',[(.1,1.1,None)],[('09/18','反創新高',1.4)],[(1.4,3.5,'stick','WA','Fed新主席，不聽話',2)]),
 Mo(10,5.0,'離5萬只差一步',[(.1,.7,'10/06'),(1.3,2.0,None)],[('10/06','最高49,968',1.3),('10/15','外資賣超3,025億',2.5)],[(2.5,5.0,'stick','W10','最後31點，薄冰破了',-2)]),
 Mo(11,7.0,'民主黨拿下國會',[(.1,1.4,'11/16'),(3.8,4.5,None)],[('11/16',f'{int(chg(c16)):,}點',2.0),('11/24','他回來了，史上最大漲點',5.0)],
    [(2.0,3.8,'paper',('黃仁勳請辭後',f'台股跌{-int(chg(c16)):,}點',(f'收盤剩\n{int(rows[c16][6]):,}點',f'單日跌幅\n{-chg(c16)/rows[c16-1][6]*100:.1f}%',f'本月累計跌\n{(1-rows[c16][6]/m0)*100:.1f}%'),'11/16','圖／台股近期走勢',plunge(c16)),'',0),(5.0,7.0,'stick','J11c','11天後，他回來了',2)],low=True),
 Mo(12,4.4,'AI融資疑慮',[(.1,1.6,None)],[('12/16','波段低點34,847',2.1)],[(2.1,4.4,'stick','H12','跌到這裡，只能許願了',-2)],low=True),
 End()]
OFF=[sum(x.sec for x in SEG[:k]) for k in range(len(SEG))]
# --- 輸出前必查
hi=lambda m:max(rows[i][4] for i in YR if rows[i][1]==m)
cl=lambda d:rows[at(d)][6]
prev=lambda i:max(rows[j][6] for j in range(i))
all_=[chg(i) for i in range(1,len(rows))]
CHECK={'1/5 首站3萬':cl('01/05')>30000>prev(at('01/05')),'2/25 站上3萬5':cl('02/25')>35000>prev(at('02/25')),'5/4 首站4萬':cl('05/04')>40000>prev(at('05/04')),
 '7/17 最大跌點':chg(at('07/17'))==min(all_),'11/24 最大漲點':chg(at('11/24'))==max(all_),'8月漲3009':round(mchg(8)[0]-mchg(8)[1])==3009,'9月創新高':hi(9)>max(hi(k) for k in range(1,9)),
 '6月創新高':hi(6)>max(hi(k) for k in range(1,6)),'全年高49,968':int(rows[PEAK][4])==49968 and rows[PEAK][2]=='10/06','低點34,847':int(rows[LOW][5])==34847 and rows[LOW][2]=='12/16','4月最強':max(range(1,13),key=lambda k:mchg(k)[0]/mchg(k)[1])==4}
if __name__=='__main__':
    for k,v in CHECK.items(): print('✓' if v else '✗ 不符',k)
    assert all(CHECK.values())
# --- 對拍：把剪接點、梗圖出現、大跌與反彈，全部挪到最近的拍子（環境變數 BPM，預設 110）
B=60/float(os.environ.get('BPM','110')); J=next(k for k,x in enumerate(SEG) if getattr(x,'m',0)==7); O7=OFF[J]; OE=OFF[-1]
AN=sorted({round(v,4) for v in [k*Hook.GAP for k in range(5)]+OFF+[o+a for o,x in zip(OFF,SEG) if isinstance(x,Mo) for a,*_ in x.shows]+[O7+1.3,O7+2.8]})
BT=[]
for v in AN: BT.append(max(round(v/B),BT[-1]+1 if BT else 0))
V=[n*B for n in BT]+[BT[-1]*B+SEG[-1].sec]; C=AN+[OE+SEG[-1].sec]
v_of=lambda c:float(np.interp(c,C,V)); c_of=lambda v:float(np.interp(v,V,C)); TOT=V[-1]
def locate(c):
    k=max(i for i,o in enumerate(OFF) if c>=o-1e-6); return k,max(0,c-OFF[k])
PLAN=[locate(c_of(n/FPS+1e-6)) for n in range(round(TOT*FPS))]
def render(j): return SEG[PLAN[j][0]].frame(PLAN[j][1]).tobytes()
if __name__=='__main__':
    N=int(len(PLAN)/FPS*SR); fx=np.zeros(N)
    for o0,x in zip(OFF,SEG):
        for a_,k in x.sounds():
            o=int(v_of(o0+a_)*SR); w=snd(k)[:max(0,N-o)]; fx[o:o+len(w)]+=w
    au=np.tanh(fx*.95)*.9; w=wave.open('out/D_fx.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((au*32000).astype('<i2').tobytes()); w.close()
    import json; json.dump(dict(beat=B,crash=v_of(O7+1.3),resume=v_of(O7+2.8),end=v_of(OE),total=TOT),open('out/D_timing.json','w'))
    for x,o0 in zip(SEG,OFF): print(f'{v_of(o0):5.1f}',type(x).__name__,getattr(x,'m',''),end=' | ')
    ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','out/D_fx.wav','-c:v','libx264','-crf','23','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',OUT],stdin=subprocess.PIPE)
    with Pool() as P:
        for b in P.imap(render,range(len(PLAN)),chunksize=4): ff.stdin.write(b)
    ff.stdin.close(); assert ff.wait()==0; print('\n完成',len(PLAN)/FPS)
