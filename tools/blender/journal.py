"""La une du journal de la page « Le brief » et l'écran du « Terminal » : du vrai texte, aucun chiffre inventé.

    python tools/blender/journal.py <dossier>        # écrit <dossier>/journal.png et ecran.png (Playwright)
"""

import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

TEXT = """Chaque matin, FinVeille lit les dépêches de dizaines de sources, garde celles qui comptent et les explique en
français simple. Le brief tient en quelques minutes : ce qui a bougé, pourquoi, et ce qui est prévu dans la journée. Un
indice regroupe plusieurs entreprises : quand il monte, la plupart d'entre elles montent, mais pas toutes. Le rendement
d'une obligation baisse quand son prix grimpe. Une banque centrale relève ses taux pour freiner la hausse des prix, et
les abaisse pour soutenir l'activité. Un dividende est la part du bénéfice versée aux actionnaires. Diversifier, c'est
répartir son argent pour qu'une mauvaise nouvelle ne pèse pas sur tout. Rien ici n'est un conseil en investissement."""
HTML = f"""<meta charset=utf-8><style>*{{box-sizing:border-box}}body{{margin:0;width:1150px;height:1500px;background:#ece7db;
color:#1c1b1a;font-family:Inter,sans-serif;padding:52px 56px;overflow:hidden}}.t{{display:flex;justify-content:space-between;font-size:17px;
border-bottom:2px solid #222;padding-bottom:12px}}h1{{font-size:148px;letter-spacing:-7px;margin:14px 0 8px;line-height:1.05;text-align:center}}
h2{{font-size:66px;line-height:1.06;letter-spacing:-2px;margin:26px 0 16px}}.d{{font-size:25px;line-height:1.35;color:#3a3835;margin-bottom:22px}}
.c{{columns:3;column-gap:30px;font-size:17.5px;line-height:1.5;text-align:justify;hyphens:auto}}svg{{display:block;width:100%;margin:0 0 20px}}
h3{{font-size:25px;line-height:1.15;margin:16px 0 8px}}</style><body lang=fr><div class=t><span>Édition du matin</span><span>finveille.com</span>
<span>L’actualité financière</span></div><h1>FinVeille</h1><div class=t></div><h2>Ce qu’il faut savoir avant l’ouverture</h2>
<div class=d>Les marchés, l’économie et les entreprises, expliqués simplement, chaque matin.</div>
<svg viewBox="0 0 1040 330"><rect width=1040 height=330 fill="#d3ccbc"/>{''.join(f'<path d="M0 {y}H1040" stroke="#b9b1a0"/>' for y in range(50, 330, 56))}
<path d="M0 262C90 240 130 270 210 226S330 250 410 190 540 214 620 148 760 176 840 104 960 96 1040 52V330H0Z" fill="#2b4fae" opacity=.28 />
<path d="M0 262C90 240 130 270 210 226S330 250 410 190 540 214 620 148 760 176 840 104 960 96 1040 52" fill=none stroke="#23408f" stroke-width=8 /></svg>
<div class=c>{TEXT}<h3>Lire un graphique</h3>{TEXT}<h3>Les mots de la bourse</h3>{TEXT}</div>"""

SCREEN = """<meta charset=utf-8><style>*{box-sizing:border-box}body{margin:0;width:1200px;height:900px;background:#050a14;color:#8fb0ff;
font:600 34px/1.5 monospace;padding:44px 52px}b{color:#6ee7a8}.t{display:flex;justify-content:space-between;color:#fff;border-bottom:3px solid #2d4a9c;
padding-bottom:16px;font-size:44px}.g{display:grid;grid-template-columns:1fr 1fr;gap:26px;margin-top:30px}.g div{border:3px solid #22376f;padding:18px 24px}
svg{width:100%;margin-top:30px;border:3px solid #22376f}</style><div class=t><span>FINVEILLE TERMINAL</span><b>EN LIGNE</b></div>
<div class=g><div><b>F1</b> COURS<br><b>F2</b> ACTUS</div><div><b>F3</b> TAUX<br><b>F4</b> ALERTES</div></div>
<svg viewBox="0 0 1100 330"><path d="M0 80H1100M0 165H1100M0 250H1100" stroke="#16264d" stroke-width=3 /><path fill=none stroke="#6ee7a8"
stroke-width=7 d="M0 270 60 250 120 262 190 214 250 232 320 176 390 206 460 150 530 172 600 130 670 160 740 104 810 128 880 78 950 98 1020 52 1100 40"/></svg>
<div style="margin-top:26px">&gt; tape un nom <span style="background:#8fb0ff">&nbsp;</span></div>"""

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
    page = browser.new_page(viewport={"width": 1150, "height": 1500}, device_scale_factor=2)
    page.set_content(HTML)
    page.wait_for_timeout(300)
    page.screenshot(path=str(Path(sys.argv[1]) / "journal.png"))
    page.set_viewport_size({"width": 1200, "height": 900})
    page.set_content(SCREEN)
    page.screenshot(path=str(Path(sys.argv[1]) / "ecran.png"))
    browser.close()
