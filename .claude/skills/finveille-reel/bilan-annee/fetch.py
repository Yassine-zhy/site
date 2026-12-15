"""Données du bilan annuel CAC 40 : 1 000 € le 1er jour de bourse → dernière clôture complète.
Usage : python fetch.py FIN (ex. 2026-12-11), depuis ce dossier, avec finveille/ accessible."""
import sys, json, pandas as pd, yfinance as yf
sys.path.insert(0, '../../../../finveille'); from core.market import CAC40
FIN = sys.argv[1]; names = {c[0]: c[1] for c in CAC40}
d = yf.download(list(names), start='2026-01-02', end=pd.Timestamp(FIN)+pd.Timedelta(days=1), auto_adjust=True, progress=False)['Close'].ffill()
x = yf.download('^FCHI', start='2026-01-02', end=pd.Timestamp(FIN)+pd.Timedelta(days=1), auto_adjust=True, progress=False)['Close'].squeeze()
assert not d.iloc[-1].isna().any(), "clôture incomplète : prendre la veille"
v = d/d.iloc[0]*1000; rank = v.iloc[-1].sort_values(ascending=False)
top, flop = list(rank.index[:3]), list(rank.index[-3:][::-1])
out = {'dates': [t.strftime('%Y-%m-%d') for t in v.index], 'end': FIN,
       'cac': [round(float(a/x.iloc[0]*1000), 1) for a in x.reindex(v.index).ffill()],
       'series': {names[k]: [round(float(a), 1) for a in v[k]] for k in top+flop},
       'rank': [[names[k], round(float(r))] for k, r in rank.items()]}
json.dump(out, open('data.json', 'w'), ensure_ascii=False); print(out['rank'][:3], out['rank'][-3:])
