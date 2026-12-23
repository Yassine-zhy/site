import sys,functools,http.server,threading,os
from playwright.sync_api import sync_playwright
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
D=os.path.dirname(os.path.abspath(__file__)); a=sys.argv[1:]
sv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Q,directory=D));threading.Thread(target=sv.serve_forever,daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--use-angle=swiftshader","--enable-unsafe-swiftshader"]); pg=b.new_page(viewport={"width":1080,"height":1920}); pg.on("pageerror",lambda e:print("ERR",e)); pg.on("console",lambda m:m.type=="error" and print(m.text))
    pg.goto(f"http://127.0.0.1:{sv.server_port}/duel.html"); pg.wait_for_function("window.ready",timeout=60000)
    if a[0]=="chk":
        print(pg.evaluate("info()"))
        for t in a[1:]: pg.evaluate(f"render({t})"); pg.screenshot(path=f"{D}/chk_{t}.jpg",type="jpeg",quality=90)
    else:
        w,n=int(a[1]),int(a[2]); tot=pg.evaluate("Math.round(D*60)"); os.makedirs(D+"/fr2",exist_ok=True)
        for k in range(w,tot,n):
            f=f"{D}/fr2/{k:05d}.jpg"
            pg.evaluate(f"render({k}/60)"); pg.screenshot(path=f,type="jpeg",quality=95)
