import os,base64,json
from playwright.sync_api import sync_playwright
D=os.path.dirname(os.path.abspath(__file__))+"/"; d=json.load(open(D+"data.json"))
NB=" "; fr=lambda v:f"{v:,}".replace(",",NB)
st,mc,rms,ker=d['STMPA.PA'],d['MC.PA'],d['RMS.PA'],d['KER.PA']
pc=lambda x:(f"+{x['pct']:.0f}" if x['pct']>0 else f"−{abs(x['pct']):.0f}")+NB+"%"
OV={
 "a":(["Ceux qui ont mis 1"+NB+"000"+NB+"€","sur STMicro en janvier"],510,f"{fr(st['v1000'])}{NB}€ ({pc(st)})","#6ee7a8"),
 "b":(["Ceux qui ont mis 1"+NB+"000"+NB+"€ sur LVMH","« parce que c’est du solide »"],510,f"{fr(mc['v1000'])}{NB}€ ({pc(mc)})","#ff5d73"),
 "c":(["Et ceux qui ont pris","Hermès et Kering…"],380,f"{fr(rms['v1000'])}{NB}€ et {fr(ker['v1000'])}{NB}€","#ff5d73"),
 "d":(["Et toi, t’étais","dans quelle équipe ? 👇"],510,None,None)}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":1920})
    pg.on("pageerror",lambda e:print("ERR",e)); pg.goto("file://"+D+"page.html"); pg.wait_for_timeout(500)
    for k,(l,y,s,c) in OV.items():
        u=pg.evaluate(f"overlay({json.dumps(l)},{y},{json.dumps(s)},{json.dumps(c)}),document.getElementById('f').toDataURL('image/png')")
        open(D+f"ov_{k}.png","wb").write(base64.b64decode(u.split(",")[1]))
    b.close()
print({k:v[2] for k,v in OV.items()})
