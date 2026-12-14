import os,base64,json,subprocess
from playwright.sync_api import sync_playwright
D=os.path.dirname(os.path.abspath(__file__))+"/"; FPS=30
open(D+"race.html","w").write(open(D+"page.html").read().replace("__DATA__",open(D+"data.json").read()))
def save(pg,expr,path):
    u=pg.evaluate(expr+",document.getElementById('f').toDataURL('image/png')"); open(path,"wb").write(base64.b64decode(u.split(",")[1]))
os.makedirs(D+"ov",exist_ok=True); os.makedirs(D+"card",exist_ok=True); os.makedirs(D+"poll",exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":1920})
    pg.on("pageerror",lambda e:print("ERR",e)); pg.goto("file://"+D+"race.html"); pg.wait_for_timeout(800)
    for k in ["hook","tete","billets"]: save(pg,f"overlay('{k}')",D+f"ov/{k}.png")
    for n in range(int(2.6*FPS)): save(pg,f"card({n/FPS})",D+f"card/{n:04d}.png")
    for n in range(int(2.8*FPS)): save(pg,f"poll({n/FPS})",D+f"poll/{n:04d}.png")
    b.close()
print("ok")
