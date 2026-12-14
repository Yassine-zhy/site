"""Récompense « Écris ton année de naissance » : python mon_chiffre.py 2003 → chiffre-2003.png (1080×1350)."""
import sys,os,json
D=os.path.dirname(os.path.abspath(__file__))+"/"; os.chdir(D); sys.path.insert(0,D)
import fetch
from playwright.sync_api import sync_playwright
NB=' '
def fr(v,d=0): s=f"{v:,.{d}f}".replace(",","X").replace(".",",").replace("X",NB); return s
def page(it,asof):
    c=it["curve"]; pc=it["paidCurve"]; mx=max(c); n=len(c); W,H=936,330
    pts=lambda a:" ".join(f"{W*i/(n-1):.1f},{H-H*v/mx:.1f}" for i,v in enumerate(a))
    age=int(asof[-4:])-it["year"]
    return f"""<html><head><meta charset=utf-8><style>
body{{margin:0}}#c{{width:1080px;height:1350px;position:relative;overflow:hidden;font-family:Inter;color:#fff;background:#070b16}}
.bg{{position:absolute;inset:0;background:url(img/bebe.jpg) center 60%/cover;filter:brightness(.3) saturate(.8)}}
.in{{position:absolute;inset:0;padding:70px 72px;background:linear-gradient(#070b16dd,#070b1655 45%,#070b16f2)}}
.pill{{display:inline-block;background:#6ee7a8;color:#070b16;font:800 30px Inter;padding:8px 22px;border-radius:30px;white-space:nowrap}}
h1{{font:900 64px "Inter Display";margin:22px 0 0;letter-spacing:-1px;white-space:nowrap}} h1 mark{{background:#3b6cff;color:#fff;padding:0 14px}}
.big{{font:900 150px "Inter Display";color:#6ee7a8;letter-spacing:-3px;margin:30px 0 0;white-space:nowrap;text-shadow:0 0 40px #6ee7a855}}
.box{{background:#fff;color:#070b16;border-radius:24px;padding:22px 28px;font:500 30px Inter;line-height:1.4;margin-top:18px}}
.box b{{font-weight:800}} .g{{color:#13a35e;font-weight:800}} .bl{{color:#3b6cff;font-weight:800}}
svg{{margin-top:34px;overflow:visible}}
.foot{{position:absolute;left:40px;right:40px;bottom:40px;text-align:center;font:400 19px Inter;color:#8a93a6;line-height:1.45}} .foot div{{white-space:nowrap}}
.brand{{display:flex;align-items:center;gap:28px;margin-top:14px}} .brand hr{{flex:1;border:0;height:2px;background:#ffffff55}} .brand img{{height:50px}}
.cr{{position:absolute;right:28px;top:22px;font:500 17px Inter;color:#dfe5f0;background:#070b16b0;padding:4px 12px;border-radius:14px}}
</style></head><body><div id=c><div class=bg></div><div class=in>
<span class=pill>Ton chiffre 🎂</span>
<h1>Né(e) en <mark>{it['year']}</mark></h1>
<div class=big>{fr(it['value'])}&nbsp;€</div>
<div class=box>Avec <b>100&nbsp;€ par mois</b> sur le <span class=bl>S&amp;P&nbsp;500</span> {'depuis ta naissance' if it['start']==it['year'] else 'depuis la création de l’euro (janv.&nbsp;1999)'} ({it['n']}&nbsp;versements), tes parents auraient versé <b>{fr(it['paid'])}&nbsp;€</b>. Aujourd’hui, à {age}&nbsp;ans, ça vaudrait <span class=g>{fr(it['value'])}&nbsp;€ (×{fr(it['mult'],1)})</span>.</div>
<svg width="{W}" height="{H}"><polyline points="{pts(pc)}" fill="none" stroke="#ffffff88" stroke-width="3" stroke-dasharray="10 10"/>
<polyline points="{pts(c)}" fill="none" stroke="#6ee7a8" stroke-width="6" stroke-linejoin="round"/>
<text x="0" y="{H+36}" fill="#8a93a6" font-size="24" font-weight="600">{it['start']}</text><text x="{W}" y="{H+36}" fill="#8a93a6" font-size="24" font-weight="600" text-anchor="end">aujourd’hui</text>
<text x="{W}" y="{H-H*pc[-1]/mx-16:.0f}" fill="#c9cfdb" font-size="22" text-anchor="end">versé</text></svg>
</div><div class=cr>Photo&nbsp;: Evan-Amos, domaine public</div>
<div class=foot><div>Source&nbsp;: Yahoo Finance (S&amp;P&nbsp;500, dividendes réinvestis), taux BCE, au {asof}. Sans frais ni impôts.</div>
<div>Les performances passées ne préjugent pas des performances futures. Pas un conseil en investissement.</div>
<div class=brand><hr><img src="logo-dark.svg"><hr></div></div></div></body></html>"""
if __name__=="__main__":
    ys=[int(a) for a in sys.argv[1:]]
    asof=fetch.df.index[-1].strftime('%d/%m/%Y')
    with sync_playwright() as p:
        b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":1350})
        for y in ys:
            it=fetch.calc(y); open(D+"_r.html","w").write(page(it,asof)); pg.goto("file://"+D+"_r.html"); pg.wait_for_timeout(400)
            pg.locator("#c").screenshot(path=D+f"chiffre-{y}.png"); print(y,it["paid"],it["value"],it["mult"])
        b.close()
