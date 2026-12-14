import json,os
from playwright.sync_api import sync_playwright
D=os.path.dirname(os.path.abspath(__file__))+"/"
L=sorted(json.load(open(D+("../liste.json" if os.path.exists(D+"../liste.json") else "liste.json"))),key=lambda r:-r["final"])
MOIS=['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.']
NB=' '
def dfr(s): y,m,d=map(int,s.split('-')); return f"{d} {MOIS[m-1]} {y}"
def fr(v): return f"{v:,}".replace(",",NB)
def mult(v):
    m=v/100; return "×"+(f"{m:.1f}".replace(".",",") if m<10 else f"{m:.0f}")
mx=L[0]["final"]
def page(rows,n):
    trs="".join(f"""<div class=r><div class=k>{i}</div><div class=t><b>{r['name'].replace(' ','&nbsp;')}</b><span>{r['co']} · {dfr(r['date'])}</span>
<i style="width:{max(1.2,100*r['final']/mx):.1f}%"></i></div><div class=v>{fr(r['final'])}&nbsp;€<em>{mult(r['final'])}</em></div></div>""" for i,r in rows)
    return f"""<html><head><meta charset=utf-8><style>
body{{margin:0}}#c{{width:1080px;height:1350px;position:relative;overflow:hidden;font-family:Inter;color:#fff;background:#070b16}}
.bg{{position:absolute;inset:0;background:url(chart.jpg) center/cover;filter:brightness(.28) saturate(.7)}}
.in{{position:absolute;inset:0;padding:70px 72px;background:linear-gradient(#070b16cc,#070b1666 40%,#070b16ee)}}
h1{{font:900 62px "Inter Display";margin:0 0 6px;letter-spacing:-1px;white-space:nowrap}} h1 em{{font-style:normal;color:#6ee7a8}}
.sub{{font:600 28px Inter;color:#c9cfdb;margin-bottom:34px;white-space:nowrap}}
.r{{display:flex;align-items:center;gap:22px;height:112px;border-bottom:1px solid #ffffff1f}}
.k{{font:900 34px "Inter Display";color:#6ee7a8;width:46px}}
.t{{flex:1}} .t b{{display:block;font:800 32px Inter;white-space:nowrap}} .t span{{font:500 22px Inter;color:#8a93a6;white-space:nowrap}}
.t i{{display:block;height:10px;border-radius:5px;background:#3b6cff;margin-top:10px}}
.v{{text-align:right;font:900 40px "Inter Display";white-space:nowrap}} .v em{{display:block;font:800 24px Inter;color:#6ee7a8;font-style:normal}}
.foot{{position:absolute;left:40px;right:40px;bottom:44px;text-align:center;font:400 19px Inter;color:#8a93a6;line-height:1.45}} .foot div{{white-space:nowrap}}
.brand{{display:flex;align-items:center;gap:28px;margin-top:16px}} .brand hr{{flex:1;border:0;height:2px;background:#ffffff55}} .brand img{{height:52px}}
</style></head><body><div id=c><div class=bg></div><div class=in>
<h1>100&nbsp;€ le jour de la sortie de… <em>{n}/2</em></h1><div class=sub>Ce que vaudraient tes 100&nbsp;€ aujourd’hui, en actions du fabricant</div>
{trs}</div>
<div class=foot><div>Cours ajustés (dividendes réinvestis), convertis en euros, au 11&nbsp;déc.&nbsp;2026 (Tokyo&nbsp;: 14&nbsp;déc.).</div>
<div>Données&nbsp;: Yahoo&nbsp;Finance. Photo&nbsp;: Negative&nbsp;Space, CC0. Ce n’est pas un conseil en investissement.</div>
<div>Les performances passées ne préjugent pas des performances futures.</div>
<div class=brand><hr><img src=logo-dark.svg><hr></div></div></div></body></html>"""
rows=list(enumerate(L,1))
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium"); pg=b.new_page(viewport={"width":1080,"height":1350})
    for n,chunk in ((1,rows[:8]),(2,rows[8:])):
        open(D+f"{n}.html","w").write(page(chunk,n)); pg.goto("file://"+D+f"{n}.html"); pg.wait_for_timeout(1000)
        pg.locator("#c").screenshot(path=D+f"liste-{n}.png")
    b.close()
