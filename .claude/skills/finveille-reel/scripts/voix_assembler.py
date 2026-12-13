import json, numpy as np, soundfile as sf, librosa, whisperx
O=__import__('sys').argv[1]; L=json.load(open(O+'/lines.json')); sr=24000; gap=0.18
out=[]; segs=[]; t=0.25; out.append(np.zeros(int(0.25*sr)))
for f,txt in L:
    a,_=librosa.load(f"{O}/{f}",sr=sr); a,_i=librosa.effects.trim(a,top_db=35)
    segs.append({"start":t,"end":t+len(a)/sr,"text":txt}); out+= [a,np.zeros(int(gap*sr))]; t+=len(a)/sr+gap
v=np.concatenate(out+[np.zeros(int(0.6*sr))]); v=v/np.abs(v).max()*0.89; sf.write(O+'/voice.wav',v,sr)
audio=whisperx.load_audio(O+'/voice.wav')
am,meta=whisperx.load_align_model(language_code="fr",device="cpu")
r=whisperx.align(segs,am,meta,audio,"cpu",return_char_alignments=False)
words=[]
for si,s in enumerate(r["segments"]):
    for w in s["words"]:
        if "start" in w: words.append({"w":w["word"],"s":round(w["start"],3),"e":round(w["end"],3),"l":si})
json.dump({"segs":segs,"words":words,"dur":len(v)/sr},open(O+'/timing.json','w'),ensure_ascii=False,indent=0)
print(len(v)/sr, len(words)); print([ (s['start'],s['end']) for s in segs])
