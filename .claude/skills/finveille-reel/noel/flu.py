import sys,functools,http.server,threading
from playwright.sync_api import sync_playwright
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(s,*a):pass
sv=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Q,directory="."));threading.Thread(target=sv.serve_forever,daemon=True).start()
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/opt/pw-browsers/chromium",args=["--use-angle=swiftshader","--enable-unsafe-swiftshader"]);g=b.new_page(viewport={"width":1080,"height":1920});g.goto(f"http://127.0.0.1:{sv.server_port}/duel.html");g.wait_for_function("window.ready")
    # position verticale des montants : plus gros saut entre deux images à 60 i/s, et débordements de texte
    print(g.evaluate("""()=>{let M=[],prev=null,out=new Set();for(let k=0;k<D*60;k+=1){if(k%1)continue;const t=k/60;render(t);const y=[...document.querySelectorAll('.v:not(.plus)')].map(e=>parseFloat(e.style.top));if(prev)y.forEach((v,i)=>M.push([Math.abs(v-prev[i]).toFixed(1)*1,t.toFixed(2),i]));prev=y;
    if(k%15==0)document.querySelectorAll('.v,#ti,#cap .c,#yr,#pd').forEach(e=>{if(!e.textContent||e.style.opacity==='0')return;const r=e.getBoundingClientRect();if(r.width<1080&&(r.left<30||r.right>1050))out.add(e.textContent)})}
    M.sort((a,b)=>b[0]-a[0]);return [M.slice(0,6),[...out]]}"""))
