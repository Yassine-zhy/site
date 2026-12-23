import yfinance as yf,datetime as D
for s in "CS.PA TTE.PA SU.PA AIR.PA ^IBEX".split():
    try: m=yf.Ticker(s).get_info(); print(s,m.get("regularMarketPrice"),m.get("regularMarketPreviousClose"),round(m["regularMarketChangePercent"],2),D.datetime.utcfromtimestamp(m["regularMarketTime"]))
    except Exception as e:
        h=yf.Ticker(s).history_metadata if 0 else None; t=yf.Ticker(s); t.history(period="1d"); m=t.history_metadata; print(s,m.get("regularMarketPrice"),m.get("chartPreviousClose"),D.datetime.utcfromtimestamp(m["regularMarketTime"]),"meta")
