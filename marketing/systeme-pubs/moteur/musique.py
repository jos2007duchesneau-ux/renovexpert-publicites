# Musique originale de la publicité (synthèse numpy) : aucune œuvre tierce, donc libre de droits.
import numpy as np, wave
SR=44100; DUR=26.5; BPM=120; BEAT=60/BPM; N=int(SR*DUR)
L=np.zeros(N); R=np.zeros(N)
t_all=np.arange(N)/SR
def add(sig,start,gain=1.0,pan=0.0):
    i=int(start*SR); j=min(N,i+len(sig))
    if i>=N: return
    s=sig[:j-i]*gain; L[i:j]+=s*(1-pan)*0.5*2**0.5/1.4142*1.4142/2*2; R[i:j]+=s*(1+pan)*0.5
def env(n,a=0.005,d=0.2,sus=0.0,rel=0.05):
    t=np.arange(n)/SR; e=np.minimum(1,t/a)*np.exp(-t/d)*(1-sus)+sus
    e[-int(rel*SR):]*=np.linspace(1,0,int(rel*SR)); return e
def kick(g=1.0):
    n=int(0.35*SR); t=np.arange(n)/SR; f=50+90*np.exp(-t*30); ph=2*np.pi*np.cumsum(f)/SR
    return np.sin(ph)*np.exp(-t*9)*g
def noise(n): return np.random.default_rng(1).uniform(-1,1,n)
def hat(open_=False):
    n=int((0.18 if open_ else 0.05)*SR); x=noise(n); x=np.diff(np.concatenate([[0],x]))
    return x*np.exp(-np.arange(n)/SR*(12 if open_ else 60))*0.35
def clap():
    n=int(0.22*SR); x=noise(n)*np.exp(-np.arange(n)/SR*18)
    for k in (0.008,0.016): x[int(k*SR):]+=noise(n-int(k*SR))*np.exp(-np.arange(n-int(k*SR))/SR*25)*0.6
    return x*0.45
def saw(f,n): t=np.arange(n)/SR; return 2*((t*f)%1)-1
def lp(x,a): # passe-bas simple 1 pôle
    y=np.zeros_like(x); acc=0.0
    for i in range(len(x)): acc+=a*(x[i]-acc); y[i]=acc
    return y
NOTE=lambda m:440*2**((m-69)/12)
# --- A : 0 → 7 s : tension (pad mineur étouffé, battement de cœur, tic-tac) ---
pad_a=np.zeros(int(7.2*SR))
for m in (57,60,64): pad_a+=saw(NOTE(m),len(pad_a))+saw(NOTE(m)*1.003,len(pad_a))
pad_a=lp(pad_a*0.08,0.02)*np.minimum(1,np.arange(len(pad_a))/SR/1.5)
add(pad_a,0,0.9)
for b in range(14):
    tb=b*BEAT
    if b%2==0: add(kick(0.55),tb,0.8)
    add(hat(),tb+BEAT/2,0.45,pan=0.3)
# coup d'accroche à 0 s et riser 5,2 → 7 s
add(kick(1.0),0.0,0.9); 
rn=int(1.8*SR); riser=lp(noise(rn),0.05)*np.linspace(0,1,rn)**2*0.6; add(riser,5.2,1.0)
# --- impact à 7 s ---
add(kick(1.2),7.0,1.0); cr=noise(int(1.5*SR))*np.exp(-np.arange(int(1.5*SR))/SR*3)*0.35; add(lp(cr,0.4),7.0,1.0)
# --- B : 7 → 25 s : énergie (C G Am F), 4 temps par accord ---
prog=[(48,[60,64,67]),(43,[59,62,67]),(45,[60,64,69]),(41,[60,65,69])]
start=7.0; bar=4*BEAT
nb=int((25.0-start)/bar)
for k in range(nb):
    t0=start+k*bar; root,ch=prog[k%4]
    for b in range(4):
        tb=t0+b*BEAT
        add(kick(1.0),tb,0.9)
        if b%2==1: add(clap(),tb,0.8)
        add(hat(True),tb+BEAT/2,0.35,pan=-0.2)
        # basse en croches
        for s in (0,0.5):
            n=int(BEAT/2*SR); add(lp(saw(NOTE(root),n),0.08)*env(n,0.003,0.12,0.2,0.02),tb+s*BEAT,0.55)
    # nappe
    n=int(bar*SR); pad=sum(saw(NOTE(m),n)+saw(NOTE(m)*1.004,n) for m in ch); add(lp(pad*0.05,0.04)*env(n,0.08,4,0.6,0.1),t0,0.7)
    # arpège pincé en doubles croches
    for s in range(16):
        m=ch[s%3]+(12 if s%4==3 else 0); n=int(0.2*SR)
        add(lp(saw(NOTE(m+12),n),0.25)*env(n,0.002,0.07,0,0.02),t0+s*BEAT/4,0.16,pan=0.25 if s%2 else -0.25)
# --- fin : accord final et queue ---
n=int(1.5*SR); fin=sum(saw(NOTE(m),n) for m in (48,60,64,67)); add(lp(fin*0.08,0.05)*env(n,0.01,0.8,0,0.3),25.0,1.0); add(kick(1.2),25.0,1.0)
mix=np.stack([L,R],1); mix/=np.max(np.abs(mix))*1.12
mix[-int(0.4*SR):]*=np.linspace(1,0,int(0.4*SR))[:,None]
w=wave.open("musique.wav","wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes()); w.close()
print("musique.wav", DUR, "s")
