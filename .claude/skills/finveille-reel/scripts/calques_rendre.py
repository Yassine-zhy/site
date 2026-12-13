import sys
from playwright.sync_api import sync_playwright
import os
D=os.environ.get("REEL_DIR",".").rstrip("/")+"/"
fps=30; only=[float(x) for x in sys.argv[1:]]
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium"); pg=b.new_page(viewport={"width":1080,"height":1920})
    pg.goto("file://"+D+"ov.html"); pg.wait_for_timeout(800)
    tot=pg.evaluate("D"); ts=only or [n/fps for n in range(int(tot*fps))]
    for n,t in enumerate(ts):
        pg.evaluate(f"render({t})")
        name=f"chk_{t}.png" if only else f"ov/{n:05d}.png"
        pg.locator("#f").screenshot(path=D+name,omit_background=not only)
    b.close(); print(tot,len(ts))
