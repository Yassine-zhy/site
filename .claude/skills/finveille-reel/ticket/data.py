"""Données du jour → data.json (ticket + mosaïque) et tableau de contrôle."""
import yfinance as yf, json, sys, datetime as dt
sys.path.insert(0,"/home/user/site-bu/finveille"); from core.market import CAC40
SHORT={"Schneider Electric":"Schneider","Crédit Agricole":"Crédit Agricole","Société Générale":"Société Gén.","Unibail-Rodamco-Westfield":"Unibail-RW",
"EssilorLuxottica":"EssilorLux.","STMicroelectronics":"STMicro","Teleperformance":"Teleperf.","Dassault Systèmes":"Dassault Sys.","Bureau Veritas":"Bureau Veritas","Pernod Ricard":"Pernod Ricard"}
def chg(t):
    d=yf.download(t,period="10d",interval="1d",progress=False)["Close"].squeeze().dropna()
    i=yf.download(t,period="1d",interval="5m",progress=False)["Close"].squeeze().dropna()
    return d,i
M=[("NIKKEI","^N225",False),("DAX","^GDAXI",False),("EURO STOXX 50","^STOXX50E",False),("S&P 500","^GSPC",True),("NASDAQ","^IXIC",True),
   ("PÉTROLE BRENT","BZ=F",True),("OR","GC=F",True),("BITCOIN (€)","BTC-EUR",True),("EURO/DOLLAR","EURUSD=X",True)]
today=dt.date(2026,12,14); rows=[]; table=[]
for n,t,live in M:
    d,i=chg(t)
    if t=="^N225":  # le tableau journalier n'a pas encore la séance du 14 : clôture = dernier point intrajournalier
        prev=float(d[d.index.date<today].iloc[-1]); last=float(i.iloc[-1]); ts=str(i.index[-1])
    elif t=="BTC-EUR":  # 24 h/24 : variation depuis la veille à la même heure n'existe pas ici ; on prend clôture de la veille
        prev=float(d[d.index.date<today].iloc[-1]); last=float(i.iloc[-1]); ts=str(i.index[-1])
    else:
        prev=float(d[d.index.date<today].iloc[-1]); last=float(i.iloc[-1]) if len(i) else float(d.iloc[-1]); ts=str(i.index[-1]) if len(i) else "clôture"
    c=100*(last/prev-1); rows.append(dict(n=n,c=round(c,2),live=live)); table.append((n,prev,last,c,ts))
d,i=chg("^FCHI"); cprev=float(d[d.index.date<today].iloc[-1]); clast=float(d.iloc[-1]) if d.index[-1].date()==today else float(i.iloc[-1])
total=100*(clast/cprev-1); table.append(("CAC 40",cprev,clast,total,str(i.index[-1])))
tiles=[]
for tk,name,sec in CAC40:
    dd=yf.download(tk,period="10d",interval="1d",progress=False)["Close"].squeeze().dropna()
    pv=float(dd[dd.index.date<today].iloc[-1]); lv=float(dd.iloc[-1]); assert dd.index[-1].date()==today, tk
    tiles.append(dict(n=SHORT.get(name,name),full=name,t=tk,c=round(100*(lv/pv-1),2)))
tiles.sort(key=lambda x:-x["c"])
for n,a,b,c,ts in table: print(f"{n:16} {a:12.3f} -> {b:12.3f} {c:+6.2f}%  {ts}")
print("CAC 40 valeurs :", " | ".join(f"{t['n']} {t['c']:+.2f}" for t in tiles))
fr=lambda v:f"{v:,.2f}".replace(","," ").replace(".",",")
out=dict(lines=rows,total=round(total,2),cacLast=fr(clast)+" PTS",tiles=tiles,best=0,worst=len(tiles)-1,stamp="PAYÉ" if total>=0 else "REMBOURSÉ",
 day="Lundi 14 décembre 2026",stampLine="LUN. 14/12/2026 · "+sys.argv[1] if len(sys.argv)>1 else "LUN. 14/12/2026",
 note="* SÉANCE EN COURS À "+(sys.argv[1] if len(sys.argv)>1 else ""),when="lundi 14 déc. 2026",
 src="Données : Yahoo Finance, lundi 14 déc. 2026 à "+(sys.argv[1].replace(':',' h ') if len(sys.argv)>1 else "")+" (Paris). Pas un conseil en investissement.")
json.dump(out,open("data.json","w"),ensure_ascii=False,indent=1)
