import sys,os,base64
from playwright.sync_api import sync_playwright
D=os.environ.get("REEL_DIR",".").rstrip("/")+"/"; fps=int(os.environ.get("FPS","30")); jpg=os.environ.get("JPG")=="1"; only=[float(x) for x in sys.argv[1:]]
os.makedirs(D+"fr",exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":1920})
    pg.on("pageerror",lambda e:print("ERR",e))
    pg.goto("file://"+D+"race.html"); pg.wait_for_timeout(1000)
    tot=pg.evaluate("D"); ts=only or [n/fps for n in range(int(tot*fps))]
    for n,t in enumerate(ts):
        u=pg.evaluate(f"render({t}),document.getElementById('f').toDataURL('image/jpeg',0.95)" if jpg else f"render({t}),document.getElementById('f').toDataURL('image/png')")
        open(D+(f"chk_{t}.png" if only else (f"fr/{n:05d}.jpg" if jpg else f"fr/{n:05d}.png")),"wb").write(base64.b64decode(u.split(",")[1]))
    b.close(); print(tot,len(ts))
