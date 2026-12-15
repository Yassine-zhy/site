"""Cherche un vrai bruitage CC0 sur Openverse et le prépare pour un montage.
Usage : python chercher.py "requête" [durée_max_s] [dossier_sortie] [nombre]
Exemple : python chercher.py "coin drop" 1.5 sons/piece 3"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request
q = sys.argv[1]; dmax = float(sys.argv[2]) if len(sys.argv) > 2 else 3; out = sys.argv[3] if len(sys.argv) > 3 else "sons"
n = int(sys.argv[4]) if len(sys.argv) > 4 else 3; UA = {"User-Agent": "FinVeilleVisuals/1.0"}
def get(u):
    for a in range(4):
        try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read()
        except Exception as e: print("  attente", e, file=sys.stderr); time.sleep(70*(a+1))
    raise SystemExit("échec " + u)
u = "https://api.openverse.org/v1/audio/?" + urllib.parse.urlencode({"q": q, "license": "cc0", "page_size": 20})
res = [r for r in json.loads(get(u))["results"] if r.get("duration") and r["duration"] <= dmax*1000 and r.get("url")][:n]
os.makedirs(out, exist_ok=True); slug = "-".join(q.split())[:30]; cr = []
for i, r in enumerate(res, 1):
    raw = "/tmp/_rs.audio"; open(raw, "wb").write(get(r["url"])); dst = f"{out}/{slug}-{i}.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", raw, "-af", "silenceremove=start_periods=1:start_threshold=-50dB,aresample=48000", "-ac", "1", "/tmp/_rs.wav"], check=True)
    peak = float(subprocess.run(["ffmpeg", "-i", "/tmp/_rs.wav", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr.split("max_volume:")[1].split("dB")[0])
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", "/tmp/_rs.wav", "-af", f"volume={-1-peak}dB", dst], check=True)
    cr.append({"fichier": dst, "titre": r["title"], "auteur": r.get("creator"), "licence": "CC0 1.0", "page": r.get("foreign_landing_url")})
    print(dst, "|", r["title"][:50], "|", r.get("creator")); time.sleep(1)
f = f"{out}/credits.json"; old = json.load(open(f)) if os.path.exists(f) else []
json.dump(old + cr, open(f, "w"), ensure_ascii=False, indent=1)
