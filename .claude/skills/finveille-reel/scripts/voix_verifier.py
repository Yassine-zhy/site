import sys, whisperx, glob, json
dev="cpu"; m=whisperx.load_model("small", dev, compute_type="int8", language="fr")
for f in sys.argv[1:]:
    a=whisperx.load_audio(f); r=m.transcribe(a, batch_size=8, language="fr")
    txt=" ".join(s["text"].strip() for s in r["segments"]); dur=len(a)/16000
    print(f.split('/')[-1], f"{dur:.1f}s", f"{len(txt.split())/dur*60:.0f} mots/min", "|", txt[:400], flush=True)
