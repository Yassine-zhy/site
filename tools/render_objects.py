"""Photographie les objets 3D des pages sur fond transparent (étape 63) : static/renders/<objet>.webp.

Ces images servent là où une vraie scène 3D serait de trop : l'en-tête sur téléphone, une page encore vide, les raccourcis
de l'accueil et d'« À propos », un navigateur sans WebGL. À relancer quand une maquette change (depuis finveille/) :
    python tools/render_objects.py                 # tous
    python tools/render_objects.py --kinds bell,globe
Il faut Playwright et Pillow.
"""

import argparse
import functools
import http.server
import io
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "renders"
KINDS = "globe,logo,coins,orb,quiz,paper,bars,duel,ring,stairs,ridges,bell,lens,bookmark,books,gear,member,console"
SIZE = 480   # le grand côté de l'image, en pixels
CLEAR = ("html, body, .stApp { background: transparent !important; } .fv-obj { outline: 0 !important; }"
         ".fv-obj-canvas { mask-image: none !important; } .fv-obj-label, .fv-obj-tip, h2 { display: none !important; }")


def shoot(port: int, kinds: list[str]) -> list[str]:
    done = []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"),
                                    args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        for kind in kinds:
            page = browser.new_page(viewport={"width": 760, "height": 660})
            page.goto(f"http://127.0.0.1:{port}/tools/vitrines_preview.html?kinds={kind}&theme=light&cols=1")
            page.wait_for_function("window.__ready && window.__fvObjs?.live?.size > 0 && window.__loaded", timeout=60_000)
            page.wait_for_timeout(400)
            page.evaluate("""() => { for (const v of window.__fvObjs.live.values()) v.visible = true;
                                     for (const s of [0.1, 3.6, 0.1, 0.1, 0.1]) window.__fvObjs.tick(s * 1000); }""")
            page.add_style_tag(content=CLEAR)
            shot = Image.open(io.BytesIO(page.locator(".fv-obj").screenshot(omit_background=True))).convert("RGBA")
            page.close()
            shot = shot.crop(shot.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox())   # au plus près de l'objet
            # l'ombre portée sort du cadre : elle s'éteint avant le bord au lieu d'être coupée net
            alpha, (w, h) = shot.getchannel("A"), shot.size
            fade = Image.linear_gradient("L").rotate(90).resize((w // 4, h))   # clair à gauche, noir à droite
            ramp = Image.new("L", (w, h), 255)
            ramp.paste(fade.transpose(Image.FLIP_LEFT_RIGHT) if fade.getpixel((0, 0)) < 128 else fade, (w - w // 4, 0))
            soft = ImageChops.multiply(alpha, ramp)
            shot.putalpha(Image.composite(alpha, soft, alpha.point(lambda a: 255 if a > 150 else 0)))
            shot.thumbnail((SIZE, SIZE), Image.LANCZOS)
            shot.save(OUT / f"{kind}.webp", quality=84, method=6)
            done.append(f"{kind} {shot.size[0]}×{shot.size[1]}, {(OUT / f'{kind}.webp').stat().st_size // 1024} Ko")
        browser.close()
    return done


def main() -> None:
    parser = argparse.ArgumentParser(description="Photographie les objets 3D de FinVeille")
    parser.add_argument("--kinds", default=KINDS)
    kinds = parser.parse_args().kinds.split(",")
    OUT.mkdir(parents=True, exist_ok=True)

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):   # pas de journal des requêtes
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with ThreadPoolExecutor(3) as pool:
        for lines in pool.map(lambda some: shoot(server.server_port, some), [kinds[i::3] for i in range(3)]):
            print("\n".join(lines))
    server.shutdown()


if __name__ == "__main__":
    sys.exit(main())
