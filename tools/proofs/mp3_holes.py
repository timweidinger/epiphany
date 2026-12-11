"""Spectral holes an MP3 encode leaves in speech: in each loud 1024-sample frame, the share of 5 to 15 kHz
bins more than 30 dB under that band's median, averaged over the clip (percent). Compare a clip at two
bitrates against its PCM take. Usage: PYTHONDONTWRITEBYTECODE=1 python3 tools/proofs/mp3_holes.py a.mp3 b.mp3 take.wav ...
"""
import cmath, math, statistics, sys, subprocess, struct
def pcm(p):
    b=subprocess.run(["ffmpeg","-v","error","-i",p,"-ac","1","-ar","44100","-f","s16le","-"],capture_output=True,check=True).stdout
    return [v/32768 for v in struct.unpack(f"<{len(b)//2}h",b)]
def fft(a):
    n=len(a)
    if n==1: return a
    e=fft(a[0::2]); o=fft(a[1::2]); w=[cmath.exp(-2j*math.pi*k/n)*o[k] for k in range(n//2)]
    return [e[k]+w[k] for k in range(n//2)]+[e[k]-w[k] for k in range(n//2)]
N=1024; win=[0.5-0.5*math.cos(2*math.pi*i/(N-1)) for i in range(N)]
lo,hi=int(5000*N/44100),int(15000*N/44100)
def holes(p):
    x=pcm(p); fr=[]
    for s in range(0,len(x)-N,N):
        seg=x[s:s+N]
        if sum(v*v for v in seg)/N < 10**(-30/10)*0.1: continue
        X=fft([seg[i]*win[i] for i in range(N)]); m=[20*math.log10(abs(X[k])+1e-12) for k in range(lo,hi)]
        med=statistics.median(m); fr.append(sum(1 for v in m if v<med-30)/len(m))
    return statistics.mean(fr) if fr else 0
for a in sys.argv[1:]: print(a, round(100 * holes(a), 2))
