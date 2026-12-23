"""100 € d'actions à chaque Noël (2016 à 2025), cours ajustés (dividendes réinvestis), convertis en euros. → data.json"""
import json, yfinance as yf, pandas as pd
T={"Apple":("AAPL","USD"),"Nintendo":("NTDOY","USD"),"Sony":("SONY","USD"),"Mattel":("MAT","USD"),"Hasbro":("HAS","USD"),"Nvidia":("NVDA","USD"),
"Amazon":("AMZN","USD"),"LVMH":("MC.PA","EUR"),"Nike":("NKE","USD"),"Netflix":("NFLX","USD"),"Disney":("DIS","USD"),"Microsoft":("MSFT","USD"),"L'Oréal":("OR.PA","EUR"),
"Lindt":("LISP.SW","CHF"),"Ferrari":("RACE","USD"),"Adidas":("ADS.DE","EUR"),"Coca-Cola":("KO","USD"),"Samsung":("005930.KS","KRW"),"Hermès":("RMS.PA","EUR"),"Ubisoft":("UBI.PA","EUR"),
"Funko":("FNKO","USD"),"GoPro":("GPRO","USD"),"Garmin":("GRMN","USD"),"Logitech":("LOGN.SW","CHF"),"CAC 40":("C40.PA","EUR"),"S&P 500":("SXR8.DE","EUR")}
fx={"USD":"EURUSD=X","CHF":"EURCHF=X","KRW":"EURKRW=X"}
d=yf.download([s for s,_ in T.values()]+list(fx.values()),start="2016-12-01",progress=False,auto_adjust=True)["Close"].ffill()
d.index=pd.to_datetime(d.index).tz_localize(None)
out={}
for n,(s,c) in T.items():
    e=d[s]/(d[fx[c]] if c!="EUR" else 1); e=e.dropna()
    if e.index[0]>pd.Timestamp("2016-12-24"): print("  court",n,e.index[0].date()); continue
    sh=0; v=pd.Series(0.0,index=e.index); buys=[]
    for y in range(2016,2026):
        t=e[:f"{y}-12-24"].index[-1]; q=100/e[t]; v[t:]+=q*e[t:]; buys.append((str(t.date()),round(float(e[t]),3)))
    out[n]=v; dr=(v/v.cummax()-1).min()
    print(f"{n:11}{v.iloc[-1]:9.0f} €  x{v.iloc[-1]/1000:.2f}  dernier {d[s].last_valid_index().date()}  max {v.max():.0f}")
w=pd.DataFrame(out)["2016-12-20":]
json.dump({"dates":[str(x.date()) for x in w.index],"series":{k:[round(float(x),2) for x in w[k].fillna(0)] for k in w}},open("data.json","w"))
print(len(w),w.index[-1])
