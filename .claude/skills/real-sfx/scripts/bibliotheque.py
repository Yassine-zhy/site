"""Bibliothèque de bruitages libres (CC0) via l'API Openverse : 3 sons par style, normalisés à -1 dBFS.
Usage : python openverse_sons.py DOSSIER_SORTIE"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request
OUT = sys.argv[1]; UA = {"User-Agent": "FinVeilleVisuals/1.0"}
STYLES = {  # style : (requête, durée max en s)
 "whoosh": ("whoosh", 1.5), "pop": ("pop bubble", 0.8), "clic": ("click button", 0.5), "ding": ("ding bell notification", 2.0),
 "caisse": ("cash register", 2.5), "riser": ("riser", 4.0), "impact": ("impact boom", 2.5), "glitch": ("glitch", 1.5),
 "disque-raye": ("record scratch", 2.0), "clavier": ("typing keyboard", 3.0)}
def get(u):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
        except Exception as e: print("  attente", e); time.sleep(70*(a+1))
    raise SystemExit("échec " + u)
CF=f"{OUT}/credits.json"; credits = json.load(open(CF)) if os.path.exists(CF) else []
for style, (q, dmax) in STYLES.items():
    if any(c["fichier"].startswith(style+"/") for c in credits): continue
    time.sleep(30)
    u = "https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode({"q": q, "license": "cc0", "page_size": 20})
    res = [r for r in json.loads(get(u))["results"] if r.get("duration") and r["duration"] <= dmax*1000 and r.get("url")]
    os.makedirs(f"{OUT}/{style}", exist_ok=True)
    for i, r in enumerate(res[:3], 1):
        raw = f"/tmp/_ov.{r['url'].rsplit('.',1)[-1][:4]}"; open(raw, "wb").write(get(r["url"]))
        dst = f"{OUT}/{style}/{style}-{i}.wav"
        # coupe le silence au début, mono 48 kHz, crête à -1 dBFS
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", "silenceremove=start_periods=1:start_threshold=-50dB,aresample=48000", "-ac", "1", "/tmp/_ov.wav"], check=True)
        vol = subprocess.run(["ffmpeg", "-i", "/tmp/_ov.wav", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
        peak = float(vol.split("max_volume:")[1].split("dB")[0]); 
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", "/tmp/_ov.wav", "-af", f"volume={-1-peak}dB", dst], check=True)
        credits.append({"fichier": f"{style}/{style}-{i}.wav", "titre": r["title"], "auteur": r.get("creator"), "licence": "CC0 1.0",
                        "source": r.get("source"), "page": r.get("foreign_landing_url"), "duree_s": round(r["duration"]/1000, 2)})
        print(style, i, r["title"][:40], r.get("creator"), flush=True); time.sleep(1)
    json.dump(credits, open(CF, "w"), ensure_ascii=False, indent=1)
json.dump(credits, open(f"{OUT}/credits.json", "w"), ensure_ascii=False, indent=1)
