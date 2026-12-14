import yfinance as yf, json, pandas as pd
items=[("Le premier iPhone","2007-06-29","AAPL","Apple"),("Le streaming Netflix","2007-01-16","NFLX","Netflix"),
("L'iPad","2010-04-03","AAPL","Apple"),("La Tesla Model S","2012-06-22","TSLA","Tesla"),
("L'entrée en Bourse de Facebook","2012-05-18","META","Meta"),("GTA V","2013-09-17","TTWO","Take-Two"),
("La Xbox One","2013-11-22","MSFT","Microsoft"),("L'enceinte Amazon Echo","2014-11-06","AMZN","Amazon"),
("L'Apple Watch","2015-04-24","AAPL","Apple"),("La Tesla Model 3","2016-03-31","TSLA","Tesla"),
("Pokémon Go","2016-07-06","7974.T","Nintendo"),("Les AirPods","2016-12-13","AAPL","Apple"),
("La Nintendo Switch","2017-03-03","7974.T","Nintendo"),("Disney+","2019-11-12","DIS","Disney"),
("La PlayStation 5","2020-11-12","6758.T","Sony"),("ChatGPT","2022-11-30","NVDA","Nvidia")]
fxc={}
def fx(code,start):
    return yf.download(code,start=pd.Timestamp(start)-pd.Timedelta(days=10),progress=False)["Close"].squeeze().dropna()
out=[]
for name,d,tk,co in items:
    p=yf.download(tk,start=d,auto_adjust=True,progress=False)["Close"].squeeze().dropna()
    code="EURJPY=X" if tk.endswith(".T") else "EURUSD=X"
    f=fx(code,d)
    # EURUSD Yahoo commence fin 2003 : ok pour 2007
    ff=f.reindex(p.index.union(f.index)).ffill().reindex(p.index).bfill()
    eur=p/ff; v=100*eur.iloc[-1]/eur.iloc[0]
    out.append(dict(name=name,date=d,start=str(p.index[0].date()),ticker=tk,co=co,final=round(float(v))))
    print(f"{name:32} {d} -> {p.index[0].date()} {tk:7} {float(p.iloc[0]):9.3f} fx {float(ff.iloc[0]):7.3f} | {p.index[-1].date()} {float(p.iloc[-1]):9.2f} fx {float(ff.iloc[-1]):7.3f} => {float(v):8.0f} €")
json.dump(out,open("liste.json","w"),ensure_ascii=False)
