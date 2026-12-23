"""La récompense : 100 € à chaque Noël (2016 à 2025), toutes les marques, à la vraie clôture du 22/12/2026."""
import json,re,pandas as pd,yfinance as yf
from concurrent.futures import ThreadPoolExecutor
d=json.load(open("data.json")); w=pd.DataFrame(d["series"],index=d["dates"]); six=json.load(open("six.json"))["s"]
T=eval("{"+re.search(r"T=\{(.*?)\}\nfx",open("fetch.py").read(),re.S).group(1)+"}")
FX={"USD":"EURUSD=X","CHF":"EURCHF=X","KRW":"EURKRW=X"}
def two(s):
    h=yf.Ticker(s).history(period="8d",interval="1h")["Close"].dropna(); g=h.groupby([str(x)[:10] for x in h.index]).last(); return s,(float(g["2026-12-21"]) if "2026-12-21" in g else None,float(g["2026-12-22"]))
need=[n for n in w if n not in six]
with ThreadPoolExecutor(5) as e: P=dict(e.map(two,[T[n][0] for n in need]+list(FX.values())))
out={n:v[-1] for n,v in six.items()}
for n in need:
    s,c=T[n]; a,b=P[s]; k=b/a if a else None
    if k is None: print("à vérifier",n); continue
    if c!="EUR": fa,fb=P[FX[c]]; k*=fa/fb
    out[n]=float(w.loc["2026-12-21",n])*k; print(n,round(w.loc["2026-12-21",n]),"→",round(out[n]),round((k-1)*100,1),"%")
json.dump(out,open("table.json","w"),ensure_ascii=False)
