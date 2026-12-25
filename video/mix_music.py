"""配樂混音（D 版）。用法: python3 mix_music.py <影片.mp4> <音效.wav> <timing.json> <Hero Down.mp3> <輸出.mp4>
配樂: "Hero Down" Kevin MacLeod (incompetech.com), CC BY 4.0，發布時必須標註作者。
弦樂鼓點 → 7/17 大跌抽空 → 從小節頭砸回來 → 巴菲特段落換成合唱尾奏。成品 -16 LUFS、峰值約 -4 dBFS。"""
import sys, subprocess, json
import numpy as np
V,FX,TJ,MU,OUT=sys.argv[1:6]; T=json.load(open(TJ)); SR=48000; B=T['beat']; N=int(T['total']*SR)
dec=lambda f,ch:np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-vn','-ac',str(ch),'-ar',str(SR),'-f','f32le','-'],capture_output=True,check=True).stdout,'f4').reshape(-1,ch).astype(float)
db=lambda x:10**(x/20); mu=dec(MU,2); fx=dec(FX,1)[:N]; fx=np.pad(fx,((0,N-len(fx)),(0,0)))
bed=np.zeros((N,2))
def put(m,a,b,fi,fo,g=0):                                    # 音樂第 m 秒 → 影片 a~b 秒（含淡入淡出）
    i,n=int(a*SR),min(int((b-a)*SR),N-int(a*SR)); w=mu[int(m*SR):int(m*SR)+n].copy(); n=len(w); t=np.arange(n)/SR
    e=np.minimum(1,t/fi if fi else 1)*np.clip((n/SR-t)/fo,0,1); bed[i:i+n]+=w*(e*db(g))[:,None]
E,X=T['end'],1.4; M1=6*B-.02; M3=191.0; M2=M1+round((48.6-(E-T['resume'])-M1)/(4*B))*4*B   # 從強拍進，回來時也落在小節頭
put(M1,0,T['crash']+.06,.01,.06); put(M2,T['resume'],E+X,.012,X); put(M3,E-.2,T['total'],X,1.8,5)
def lufs(x):
    p=subprocess.run(['ffmpeg','-hide_banner','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af','ebur128=peak=true','-f','null','-'],input=x.astype('f4').tobytes(),capture_output=True).stderr.decode(); q=p[p.rindex('Summary'):]
    return float(q.split('I:')[1].split()[0]),float(q.split('Peak:')[1].split()[0])
bed*=db(-20-lufs(bed)[0])
env=np.abs(fx[:,0]); k=int(.01*SR); pk=env[:len(env)//k*k].reshape(-1,k).max(1); g=np.zeros_like(pk); v=0
for i,p in enumerate(pk): v=max(p,v*.93); g[i]=v              # 音效一響，配樂最多讓 4 dB
duck=db(-4*np.clip(np.interp(np.arange(N),np.arange(len(g))*k,g)/.5,0,1)); mix=fx*.62+bed*duck[:,None]
def master(g):
    p=subprocess.run(['ffmpeg','-v','error','-f','f32le','-ar',str(SR),'-ac','2','-i','-','-af',f'volume={g}dB,aresample=192000,alimiter=limit=0.6:level=false:attack=2:release=60,aresample={SR}','-f','f32le','-'],input=mix.astype('f4').tobytes(),capture_output=True,check=True); return np.frombuffer(p.stdout,'f4').reshape(-1,2)
g=-16-lufs(mix)[0]
for _ in range(2): g+=-16-lufs(master(g))[0]
m=master(g)[:N]; subprocess.run(['ffmpeg','-y','-v','error','-i',V,'-f','f32le','-ar',str(SR),'-ac','2','-i','-','-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','192k','-movflags','+faststart',OUT],input=m.astype('f4').tobytes(),check=True)
print('成品 LUFS／峰值',lufs(dec(OUT,2)),' 音樂取用起點',M1,M2,M3)
