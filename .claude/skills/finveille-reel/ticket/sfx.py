"""Bruitages synthétisés (libres de droits) et mixage aux instants donnés. Usage : python sfx.py events.json out.wav duree"""
import numpy as np, json, sys, wave
SR=48000; rng=np.random.default_rng(7)
def t(d): return np.arange(int(SR*d))/SR
def env(n,a,r): x=np.ones(n); A=int(SR*a); x[:A]=np.linspace(0,1,A) if A else 1; x*=np.exp(-np.arange(n)/(SR*r)); return x
def lp(x,k): # passe-bas simple (moyenne glissante)
    return np.convolve(x,np.ones(k)/k,mode='same')
def printer(d=0.42):
    n=int(SR*d); tt=t(d); noise=rng.standard_normal(n)
    gate=(np.sin(2*np.pi*95*tt)>0.2).astype(float)            # pas du moteur
    buzz=0.5*np.sign(np.sin(2*np.pi*190*tt))*0.25
    x=(lp(noise,3)*0.6+buzz)*gate; x*=np.minimum(1,np.minimum(tt/0.02,(d-tt)/0.04)); return 0.35*x
def tic():
    d=0.035; n=int(SR*d); tt=t(d); x=np.sin(2*np.pi*3200*tt)*np.exp(-tt/0.004)+0.4*rng.standard_normal(n)*np.exp(-tt/0.002); return 0.45*x
def thud():
    d=0.5; tt=t(d); n=len(tt); f=90*np.exp(-tt/0.08)+45
    x=np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt/0.12)+0.8*lp(rng.standard_normal(n),12)*np.exp(-tt/0.015); return 0.9*x
def kaching():
    d=1.3; tt=t(d); n=len(tt)
    click=np.zeros(n); c=rng.standard_normal(int(SR*0.03))*np.exp(-np.arange(int(SR*0.03))/(SR*0.006)); click[:len(c)]+=c; click[int(SR*0.07):int(SR*0.07)+len(c)]+=0.7*c
    bell=np.zeros(n); off=int(SR*0.12); tb=tt[:n-off]
    for f,a,dc in [(2093,1,0.5),(2637,0.7,0.42),(3136,0.55,0.35),(4186,0.35,0.25),(5274,0.2,0.18)]:
        bell[off:]+=a*np.sin(2*np.pi*f*tb)*np.exp(-tb/dc)
    return 0.5*click+0.28*bell
def whoosh(d=0.6):
    tt=t(d); n=len(tt); x=rng.standard_normal(n); out=np.zeros(n); k0=40
    for i in range(0,n,1200):  # balayage : filtre de plus en plus ouvert puis refermé
        p=i/n; k=max(2,int(k0*(1-np.sin(np.pi*p))+2)); seg=lp(x[max(0,i-200):i+1400],k)[200 if i>0 else 0:][:1200]; out[i:i+len(seg)]+=seg
    return 0.9*out*np.sin(np.pi*tt/d)**2
def pop():
    d=0.12; tt=t(d); f=600+900*np.exp(-tt/0.02); return 0.5*np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-tt/0.035)
LIB={"print":printer,"tic":tic,"thud":thud,"kaching":kaching,"whoosh":whoosh,"pop":pop}
if __name__=="__main__":
    ev=json.load(open(sys.argv[1])); dur=float(sys.argv[3]); mix=np.zeros(int(SR*dur)+SR)
    for e in ev:
        s=LIB[e["s"]](); i=int(SR*e["t"]); g=e.get("g",1.0); mix[i:i+len(s)]+=g*s[:len(mix)-i]
    mix=mix[:int(SR*dur)]; peak=np.abs(mix).max(); mix*=10**(-1.5/20)/peak   # pic à −1,5 dBFS
    st=np.repeat((mix*32767).astype(np.int16)[:,None],2,axis=1)
    w=wave.open(sys.argv[2],"wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes()); w.close()
    print("pic avant normalisation",round(float(peak),3))
