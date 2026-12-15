"""Pose des bruitages sur une vidéo muette, sans musique. Pics sous -1 dBFS.
Usage : python mixer.py video.mp4 sortie.mp4 "0.0:whoosh/whoosh-1.wav:-6" "2.4:pop/pop-2.wav:-3" ...
(chaque repère = instant en s : fichier : gain en dB)"""
import subprocess, sys
src, dst, cues = sys.argv[1], sys.argv[2], sys.argv[3:]
ins, fc = [], []
for k, c in enumerate(cues):
    t, f, gdb = c.split(":"); ins += ["-i", f]
    fc.append(f"[{k+1}]volume={gdb}dB,adelay={int(float(t)*1000)}:all=1[a{k}]")
mix = "".join(f"[a{k}]" for k in range(len(cues)))
fc.append(f"{mix}amix=inputs={len(cues)}:normalize=0,alimiter=limit=0.89,aresample=48000[a]")
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, *ins, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]",
                "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", dst], check=True)
print(dst)
