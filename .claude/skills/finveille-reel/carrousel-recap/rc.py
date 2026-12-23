from playwright.sync_api import sync_playwright
import os
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--allow-file-access-from-files"]); pg=b.new_page(viewport={"width":1080,"height":5400}); pg.on("pageerror",lambda e:print("ERR",e))
    for r in (0,1):
        pg.goto("file://"+os.path.abspath("car.html")); pg.wait_for_timeout(900)
        for i in (1,2,3,4): pg.locator(f"#p{i}").screenshot(path=f"c{i}.png")
    print(pg.evaluate("[...document.querySelectorAll('h1,.box,.src,.st,.cd div')].filter(e=>{const r=e.getBoundingClientRect();return r.left<0||r.right>1080||e.scrollWidth>e.clientWidth+1}).map(e=>e.textContent.slice(0,40)+' '+e.scrollWidth+'/'+e.clientWidth)"))
