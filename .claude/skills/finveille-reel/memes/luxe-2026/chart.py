import os,base64,json
from playwright.sync_api import sync_playwright
D=os.path.dirname(os.path.abspath(__file__))+"/"; s=json.loads(open(D+"lvmh.json").read().replace("NaN","null"))['lv']
os.makedirs(D+"cf",exist_ok=True); FPS=30; DUR=4.0
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium"); pg=b.new_page(viewport={"width":1080,"height":1440})
    pg.on("pageerror",lambda e:print("ERR",e)); pg.goto("file://"+D+"chart.html"); pg.wait_for_timeout(500); pg.evaluate(f"setData({json.dumps(s)})")
    for f in range(int(DUR*FPS)):
        u=pg.evaluate(f"render({f/FPS}),c.toDataURL('image/jpeg',0.95)")
        open(D+f"cf/{f:04d}.jpg","wb").write(base64.b64decode(u.split(",")[1]))
    b.close()
