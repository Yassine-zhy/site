import json
from playwright.sync_api import sync_playwright
T=sorted(json.load(open("table.json")).items(),key=lambda x:-x[1]); e=lambda v:f"{round(v):,}".replace(",","\u202f")+"\u202f€"
half=(len(T)+1)//2
def col(L,s): return "".join(f'<div class="r {"x" if n in("CAC 40","S&P 500") else ""}"><i>{s+k+1}</i><b>{n}</b><em style="color:{"#6ee7a8" if v>=1000 else "#ff7089"}">{e(v)}</em></div>' for k,(n,v) in enumerate(L))
open("cadeau.html","w").write(f'''<meta charset=utf-8><style>*{{box-sizing:border-box;margin:0}}body{{width:1080px;height:1350px;font-family:Inter;color:#fff;position:relative;overflow:hidden;background:#060a18}}
.bg{{position:absolute;inset:-20px;background:url(bg.jpg) center/cover;filter:brightness(.55)}}h1{{position:absolute;left:64px;top:64px;font-size:70px;font-weight:900;letter-spacing:-.045em;line-height:1.24;white-space:nowrap}}mark{{background:#3b6cff;color:#fff;padding:0 .13em .04em}}
p{{position:absolute;left:64px;top:252px;font-size:29px;font-weight:500;color:#dbe4ff;white-space:nowrap}}.c{{position:absolute;top:318px;width:466px}}.r{{height:62px;margin-bottom:7px;border-radius:13px;background:rgba(6,12,32,.84);display:flex;align-items:center;padding:0 20px;font-size:28px;white-space:nowrap}}.r.x{{outline:2px solid #3b6cff}}
i{{font:600 20px "JetBrains Mono";color:#8fa0cc;width:42px}}b{{flex:1;font-weight:700}}em{{font:800 28px "JetBrains Mono"}}.lg{{position:absolute;left:64px;right:64px;top:1222px;display:flex;align-items:center;gap:28px}}.lg:before,.lg:after{{content:"";flex:1;height:2px;background:#fff5}}.lg img{{height:52px}}.s{{position:absolute;left:0;right:0;bottom:16px;line-height:1.4;text-align:center;font-size:18px;color:#b4bfdc;white-space:nowrap}}</style>
<div class=bg></div><h1>100 € d’actions<br>à <mark>chaque Noël</mark> 🎁</h1><p>1 000 € offerts de 2016 à 2025. Ce que ça vaut aujourd’hui :</p><div class=c style="left:64px">{col(T[:half],0)}</div><div class=c style="right:64px">{col(T[half:],half)}</div>
<div class=lg><img src=logo-dark.svg></div><div class=s>Cours ajustés (dividendes réinvestis), en euros, au 22/12/2026, sans frais<br>Pas un conseil en investissement · Photo : Aude (CC BY 4.0)</div>''')
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); g=b.new_page(viewport={"width":1080,"height":1350}); g.goto("file://"+__import__('os').path.abspath('cadeau.html')); g.wait_for_timeout(600); g.screenshot(path="cadeau.png"); b.close()
