import yfinance as yf, pandas as pd, json, sys
import os
H=os.path.dirname(os.path.abspath(__file__))+'/'
ecb=pd.read_csv(H+'dl/eurofxref-hist.csv',usecols=['Date','USD'],parse_dates=['Date']).set_index('Date')['USD'].sort_index()
spy=yf.download('SPY',start='1998-12-01',auto_adjust=True,progress=False)['Close'].squeeze()
df=pd.DataFrame({'spy':spy}); df['fx']=ecb.reindex(df.index).ffill()
df['eur']=df.spy/df.fx
last=df.index[-1]; px_last=df.eur.iloc[-1]
def calc(y):
    y0=max(y,1999); d=df[df.index>=f'{y0}-01-01']
    m=d.groupby(d.index.to_period('M')).head(1)
    m=m[m.index<last.normalize().replace(day=1)] if False else m
    sh=(100/m.eur).cumsum()
    val=sh*df.eur.reindex(m.index)  # value at each contribution date
    paid=100*len(m); v=sh.iloc[-1]*px_last
    # weekly-ish series of value for curve
    sh_daily=(100/m.eur).reindex(df.index).fillna(0).cumsum()
    s=(sh_daily*df.eur)[df.index>=m.index[0]].resample('ME').last()
    paid_s=(pd.Series(100,index=m.index).reindex(df.index).fillna(0).cumsum())[df.index>=m.index[0]].resample('ME').last()
    return dict(year=y,start=y0,n=len(m),paid=round(paid),value=round(v),mult=round(v/paid,2),
                curve=[round(x) for x in s.values],paidCurve=[round(x) for x in paid_s.values])
if __name__=='__main__':
    ys=[int(a) for a in sys.argv[1:]] or [2010,2007,2004,2000]
    out=dict(asof=last.strftime('%d/%m/%Y'),items=[calc(y) for y in ys])
    for it in out['items']: print(it['year'],it['n'],it['paid'],it['value'],it['mult'],len(it['curve']))
    print('asof',out['asof'])
    json.dump(out,open(H+'data.json','w'),ensure_ascii=False)
