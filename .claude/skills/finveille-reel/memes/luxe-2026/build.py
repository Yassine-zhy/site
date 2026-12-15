import os,base64,json
from playwright.sync_api import sync_playwright
D=os.path.dirname(os.path.abspath(__file__))+"/"; d=json.load(open(D+"data.json"))
NB=" "; fr=lambda v:f"{v:,}".replace(",",NB)
st,mc,rms,ker=d['STMPA.PA'],d['MC.PA'],d['RMS.PA'],d['KER.PA']
pc=lambda x:(f"+{x['pct']:.0f}" if x['pct']>0 else f"−{abs(x['pct']):.0f}")+NB+"%"
V,R,B="#0f9d58","#e5304a","#3b6cff"
OV={
 1:[[["Janvier 2026 : je mets",None]],[["1"+NB+"000"+NB+"€ sur ",None],["LVMH",B]],[["« le luxe, ça baisse jamais »",None]]],
 2:[[["Décembre :",None]],[[f"{fr(mc['v1000'])}{NB}€ ({pc(mc)})",R]]],
 3:[[["Pendant ce temps, ",None],["STMicro",B],[" :",None]],[[f"{fr(st['v1000'])}{NB}€ ({pc(st)})",V]]],
 4:[[["Et toi, t’étais ",None],["LVMH",B]],[["ou ",None],["STMicro",B],[" ? 👇",None]]]}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":1920})
    pg.on("pageerror",lambda e:print("ERR",e)); pg.goto("file://"+D+"page.html"); pg.wait_for_timeout(800)
    for k,l in OV.items():
        u=pg.evaluate(f"overlay({json.dumps(l)}),document.getElementById('f').toDataURL('image/png')")
        open(D+f"ov_{k}.png","wb").write(base64.b64decode(u.split(",")[1]))
    b.close()
