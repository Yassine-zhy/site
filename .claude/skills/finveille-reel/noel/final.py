"""Les 6 marques de la vidéo, avec la vraie clôture du 22/12/2026 → six.json"""
import json,pandas as pd,yfinance as yf
d=json.load(open("data.json")); w=pd.DataFrame(d["series"],index=pd.to_datetime(d["dates"]))
S={"Nvidia":"NVDA","Apple":"AAPL","Nintendo":"NTDOY","LVMH":"MC.PA","Nike":"NKE","Ubisoft":"UBI.PA"}
fx=yf.download("EURUSD=X",start="2026-12-15",progress=False)["Close"].iloc[:,0]; fx.index=fx.index.tz_localize(None); print(fx.tail(3))
w=w[list(S)][:"2026-12-22"].copy()
for n,s in S.items():
    t=yf.Ticker(s); c=t.history(period="6d",auto_adjust=True)["Close"].dropna(); c.index=c.index.tz_localize(None).normalize()
    last=c[:"2026-12-21"].iloc[-1]; new=float(t.history(period="2d",interval="5m")["Close"].dropna()[:"2026-12-22 23:59"].iloc[-1])
    k=new/last
    if s not in("MC.PA","UBI.PA"): k*=fx[:"2026-12-21"].iloc[-1]/fx[:"2026-12-22"].iloc[-1]
    w.loc["2026-12-22",n]=w.loc["2026-12-21",n]*k; print(n,round(last,2),round(new,2),round(w[n].iloc[-1]))
w=w.dropna(); json.dump({"dates":[str(x.date()) for x in w.index],"s":{k:[round(float(v),1) for v in w[k]] for k in w}},open("six.json","w"))
a,b=w[:"2021-12-24"].iloc[-1],w[:"2022-12-23"].iloc[-1]; print("2022 hors versement",((b-100*0)/a-1).round(3).to_dict())
for k in w: print(k,"max",w[k].max(),w[k].idxmax().date())
