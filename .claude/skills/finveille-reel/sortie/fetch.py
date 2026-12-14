import yfinance as yf, json, pandas as pd
items=[("PlayStation 5","2020-11-12","6758.T","EURJPY=X","Sony"),
("Nintendo Switch","2017-03-03","7974.T","EURJPY=X","Nintendo"),
("iPhone","2007-06-29","AAPL","EURUSD=X","Apple"),
("ChatGPT","2022-11-30","NVDA","EURUSD=X","Nvidia"),
("Tesla Model 3","2016-03-31","TSLA","EURUSD=X","Tesla")]
out=[]
for name,d,tk,fx,co in items:
    p=yf.download(tk,start=d,auto_adjust=True,progress=False)["Close"].squeeze().dropna()
    f=yf.download(fx,start=pd.Timestamp(d)-pd.Timedelta(days=7),progress=False)["Close"].squeeze().dropna()
    f=f.reindex(p.index,method="ffill") if True else f
    f=f.ffill().bfill()
    eur=p/f
    v=100*eur/eur.iloc[0]
    w=v.resample("W").last().dropna()
    out.append(dict(name=name,company=co,date=d,ticker=tk,start_date=str(p.index[0].date()),p0=float(p.iloc[0]),fx0=float(f.iloc[0]),end_date=str(p.index[-1].date()),p1=float(p.iloc[-1]),fx1=float(f.iloc[-1]),final=round(float(v.iloc[-1]),0),series=[round(float(x),2) for x in w]))
    print(f"{name:16} {tk:7} {p.index[0].date()} p0={float(p.iloc[0]):.3f} fx0={float(f.iloc[0]):.3f} -> {p.index[-1].date()} p1={float(p.iloc[-1]):.2f} fx1={float(f.iloc[-1]):.3f}  => {float(v.iloc[-1]):.0f} €  max={max(out[-1]['series'])}")
json.dump(out,open("data.json","w"))
