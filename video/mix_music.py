"""配樂混音（D 版）。用法: python3 mix_music.py <A|B> <影片.mp4> <音效.wav> <timing.json> <配樂資料夾> <輸出.mp4>
A 電音: "In a Heartbeat"（影片用 BPM=130 輸出）   B 史詩電音: "Hero Down" 疊上電子鼓（BPM=110）
兩者的巴菲特段落都用 "Hero Down" 尾奏。皆為 Kevin MacLeod (incompetech.com), CC BY 4.0，發布時必須標註作者；B 有改編也要註明。
成品 -14 LUFS、峰值低於 -1.5 dBFS。"""
import sys, subprocess, json
import numpy as np
MODE,V,FX,TJ,MD,OUT=sys.argv[1:7]; T=json.load(open(TJ)); SR=48000; B=T['beat']; N=int(T['total']*SR)
dec=lambda f,ch:np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-vn','-ac',str(ch),'-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout,'f4').reshape(-1,ch).astype(float)
db=lambda x:10**(x/20); hero=dec(MD+'/Hero Down.mp3',2); mu=dec(MD+'/In a Heartbeat.mp3',2) if MODE=='A' else hero; fx=dec(FX,1)[:N]; fx=np.pad(fx,((0,N-len(fx)),(0,0)))
bed=np.zeros((N,2))
def put(m,a,b,fi,fo,g=0,mu=None,bed=None):                                    # 音樂第 m 秒 → 影片 a~b 秒（含淡入淡出）
    mu=globals()['mu'] if mu is None else mu; bed=globals()['bed'] if bed is None else bed; i,n=int(a*SR),min(int((b-a)*SR),N-int(a*SR)); w=mu[int(m*SR):int(m*SR)+n].copy(); n=len(w); t=np.arange(n)/SR
    e=np.minimum(1,t/fi if fi else 1)*np.clip((n/SR-t)/fo,0,1); bed[i:i+n]+=w*(e*db(g))[:,None]
E,X,CR,RS=T['end'],1.4,T['crash'],T['resume']
def lufs(x):
    p=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af','ebur128=peak=true','-f','null','-'],input=x.astype('f4').tobytes(),capture_output=True).stderr.decode(); q=p[p.rindex('Summary'):]
    return float(q.split('I:')[1].split()[0]),float(q.split('Peak:')[1].split()[0])
def band(x,lo,hi):
    F=np.fft.rfft(x,axis=0); f=np.fft.rfftfreq(len(x),1/SR); F[(f<lo)|(f>hi)]=0; return np.fft.irfft(F,len(x),axis=0)
if MODE=='A': M1,M2=8.315,44.315                               # 強拍進場；抽空後從原曲的 drop 砸回來
else: M1=6*B-.02; M2=M1+round((48.6-(E-RS)-M1)/(4*B))*4*B
put(M1,0,CR+.06,.01,.06); put(M2,RS,E+X,.004,X)
if MODE=='B':                                                # 電子鼓組＋隨鼓點抽吸
    rng=np.random.default_rng(7); tt=lambda d:np.arange(int(d*SR))/SR; dr=np.zeros(N); pump=np.ones(N)
    x=tt(.42); kick=np.tanh(4*np.sin(2*np.pi*(46*x+(165-46)/32*(1-np.exp(-32*x))))*np.exp(-x*6.5))+.35*rng.normal(size=len(x))*np.exp(-x*400)
    x=tt(.22); nz=band(rng.normal(size=len(x)),900,7000); clap=nz/np.abs(nz).max()*(np.exp(-x*26)+.8*np.exp(-np.maximum(x-.012,0)*150)*(x>.012)+.8*np.exp(-np.maximum(x-.024,0)*150)*(x>.024))*.55
    def hat(d): x=tt(d*3); n=band(rng.normal(size=len(x)),7000,16000); return n/np.abs(n).max()*np.exp(-x/d)*.34
    oh,ch=hat(.07),hat(.02)
    def add(t,w,g=1):
        i=int(t*SR); w=w[:max(0,N-i)]; dr[i:i+len(w)]+=w*g
    x=np.arange(int(B*SR))/SR; duck1=.22+.78*np.clip((x-.05)/(B*.55),0,1)**1.3
    for a_,b_ in ((0,CR),(RS,E-.01)):
        k=0
        while a_+k*B<b_-.05:
            t=a_+k*B; add(t,kick); i=int(t*SR); L=min(len(duck1),N-i); pump[i:i+L]=duck1[:L]
            if k%2: add(t,clap)
            add(t+B/2,oh); add(t+B/4,ch,.6); add(t+3*B/4,ch,.8); k+=1
    for q in range(8): add(RS-B+q*B/8,clap,.25+.09*q)          # 砸回來前的一拍小鼓滾奏
    low=band(bed,35,140); m0=np.abs(low).max(); low=np.tanh(low/m0*5)*m0*.22   # 原曲低音加粗
    lv=db(-15-lufs(bed)[0]); bed=(bed*1.35-band(bed,20,110)*.7+low)*lv*pump[:,None]; pk=np.abs(dr).max(); bed+=(dr/pk*.36)[:,None]
main=bed*db(-15-lufs(bed)[0]); tail=np.zeros((N,2)); put(191.0,E-.2,T['total'],X,1.8,0,hero,tail); bed=main+tail*db(-19-lufs(tail)[0])
env=np.abs(fx[:,0]); k=int(.01*SR); pk=env[:len(env)//k*k].reshape(-1,k).max(1); g=np.zeros_like(pk); v=0
for i,p in enumerate(pk): v=max(p,v*.93); g[i]=v              # 音效一響，配樂最多讓 3 dB
duck=db(-3*np.clip(np.interp(np.arange(N),np.arange(len(g))*k,g)/.5,0,1)); mix=fx*.62+bed*duck[:,None]
def master(g):
    p=subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af',f'volume={g}dB,aresample=192000,alimiter=limit=0.56:level=false:attack=2:release=60,aresample={SR}','-f','f32le','-'],input=mix.astype('f4').tobytes(),capture_output=True,check=True); return np.frombuffer(p.stdout,'f4').reshape(-1,2)
g=-14-lufs(mix)[0]
for _ in range(2): g+=-14-lufs(master(g))[0]
m=master(g)[:N]; subprocess.run(['ffmpeg','-y','-v','error','-i',V,'-f','f32le','-ar',str(SR),'-ac','2','-i','-','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',OUT],input=m.astype('f4').tobytes(),check=True)
print('成品 LUFS／峰值',lufs(dec(OUT,2)),' 音樂取用起點',M1,M2)
